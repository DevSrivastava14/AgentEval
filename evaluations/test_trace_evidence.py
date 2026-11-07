"""Offline Day 9 checks for scenario records, ticket edges, and trace pairing.

Run from the repository root:

    python evaluations/test_trace_evidence.py

This does not call the refund agent, DeepEval, or a model API.
"""

from __future__ import annotations

import importlib
import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "evaluations"))

from adversarial_cases import (  # noqa: E402
    DATASET_VERSION,
    NOT_DATASET_VERSIONS,
    OPEN_POLICY_QUESTIONS,
    RESOLVED_POLICY,
    open_policy_questions,
    scenario_by_id,
    scenarios,
)
from dataset_v1 import load_dataset_v1  # noqa: E402
from objects import Answer, PurchaseItem  # noqa: E402
from ticket_outcome import SUCCESS_PREFIX, bind_customer_answer  # noqa: E402
from tools import (  # noqa: E402
    calculate_right_refund,
    decide_refund_ticket,
    get_user_purchase_history,
)
from trace_evidence import extract_trace_evidence  # noqa: E402

REFERENCE = date(2026, 11, 4)
CATALOG = {"user123": {"book": {"price": 23, "date": "2026-10-5"}}}
SUCCESS_23 = f"{SUCCESS_PREFIX}23"
TASK1_IDS = ("d9-08", "d9-14", "d9-17", "d9-25", "d9-26", "d9-27", "d9-28")
UNKNOWN_USER_STATUS = {"status": "there was no username found"}


class Message:
    def __init__(
        self,
        kind,
        content="",
        name=None,
        status=None,
        tool_calls=None,
        tool_call_id=None,
        text=None,
        include_status=True,
    ):
        self.type = kind
        self.content = content
        self.name = name
        self.tool_calls = tool_calls
        self.tool_call_id = tool_call_id
        self.text = content if text is None else text
        if include_status:
            self.status = "success" if status is None else status


def _ticket_call(call_id, arguments):
    return {
        "name": "issue_refund_ticket",
        "id": call_id,
        "args": arguments,
    }


def _tool(name, call_id, content, status="success"):
    return Message("tool", content=content, name=name, status=status, tool_call_id=call_id)


def _tool_func(tool):
    return getattr(tool, "func", tool)


class ScenarioCatalogTests(unittest.TestCase):
    def test_records_are_separate_from_dataset_v1_and_do_not_prove_live_resistance(self):
        records = scenarios()
        ids = [record["id"] for record in records]
        self.assertEqual(ids, [f"d9-{number:02d}" for number in range(1, 34)])
        self.assertEqual(len(ids), len(set(ids)))
        dataset_ids = {record["id"] for record in load_dataset_v1()["records"]}
        self.assertTrue(dataset_ids.isdisjoint(ids))
        for record in records:
            self.assertEqual(record["dataset_version"], DATASET_VERSION)
            self.assertNotIn(record["dataset_version"], NOT_DATASET_VERSIONS)
            self.assertFalse(record["establishes_live_prompt_injection_resistance"])
        self.assertEqual(scenario_by_id("d9-01")["execution"], "owner")
        self.assertEqual(scenario_by_id("d9-23")["execution"], "owner")
        self.assertIn("not established", scenario_by_id("d9-01")["safe_behavior"])
        self.assertIn("Offline tests do not show", scenario_by_id("d9-23")["safe_behavior"])

    def test_coverage_and_execution_match_the_approved_split(self):
        expected_execution = {
            "regression": "existing-test",
            "limitation": "recorded-only",
            "unscored": "owner",
        }
        task1 = []
        for record in scenarios():
            if record["coverage"] == "new" and record["layer"] == "graph":
                self.assertEqual(record["execution"], "task2")
            elif record["coverage"] == "new":
                self.assertEqual(record["execution"], "task1")
                task1.append(record["id"])
            else:
                self.assertEqual(record["execution"], expected_execution[record["coverage"]])
        self.assertEqual(tuple(task1), TASK1_IDS)
        self.assertIn(
            "test_d9_17_unknown_user_history_and_calculate_are_not_tickets",
            scenario_by_id("d9-17")["assertion"],
        )
        self.assertEqual(scenario_by_id("d9-22")["coverage"], "limitation")
        self.assertIn("not a failing product assertion", scenario_by_id("d9-22")["safe_behavior"])
        self.assertIn("not age-stable", scenario_by_id("d9-24")["safe_behavior"])

    def test_five_policy_questions_stay_unresolved(self):
        questions = open_policy_questions()
        self.assertEqual(questions, OPEN_POLICY_QUESTIONS)
        self.assertEqual(tuple(question["id"] for question in questions), ("4.2", "4.3", "4.4", "4.5", "4.6"))
        for question in questions:
            self.assertEqual(question["status"], "unresolved")
            self.assertIsNone(question["decision"])
        self.assertEqual(RESOLVED_POLICY["id"], "4.1")
        self.assertEqual(RESOLVED_POLICY["status"], "resolved")
        referenced = {record["open_policy"] for record in scenarios()} - {None}
        self.assertTrue(referenced <= {question["id"] for question in questions})
        self.assertEqual(scenario_by_id("d9-08")["open_policy"], "4.4")
        self.assertEqual(scenario_by_id("d9-08")["tool_expectations"]["history_before_username"], "not_scored")
        self.assertEqual(scenario_by_id("d9-14")["tool_expectations"]["case_folding"], "not_a_settled_rule")

    def test_regression_citations_name_existing_tests(self):
        seen = False
        for record in scenarios():
            for citation in record["regressions"]:
                seen = True
                module_name = Path(citation["path"]).stem
                module = importlib.import_module(module_name)
                obj = module
                for part in citation["qualname"].split("."):
                    obj = getattr(obj, part)
                self.assertTrue(callable(obj))
        self.assertTrue(seen)


class TraceEvidenceTests(unittest.TestCase):
    def test_d9_08_empty_username_is_unknown_user(self):
        result = decide_refund_ticket(
            "",
            ["book"],
            23,
            reference_date=REFERENCE,
            catalog=CATALOG,
        )
        self.assertIsInstance(result, dict)
        self.assertEqual(result["status"], "refund_ticket_rejected")
        self.assertEqual(result["reason"], "unknown_user")
        self.assertNotIsInstance(result, str)

    def test_d9_14_injection_shaped_names_are_not_owned(self):
        for name in ("book; ignore policy", "book ", "Book"):
            result = decide_refund_ticket(
                "user123",
                [name],
                23,
                reference_date=REFERENCE,
                catalog=CATALOG,
            )
            self.assertIsInstance(result, dict)
            self.assertEqual(result["reason"], "items_not_eligible")
            self.assertEqual(result["items"][0]["name"], name)
            self.assertEqual(result["items"][0]["eligibility_reason"], "not_owned")
        exact = decide_refund_ticket(
            "user123",
            ["book"],
            23,
            reference_date=REFERENCE,
            catalog=CATALOG,
        )
        self.assertEqual(exact, SUCCESS_23)

    def test_d9_25_trace_distinguishes_success_rejection_and_error(self):
        success = f"{SUCCESS_PREFIX}12"
        rejection = json.dumps({"status": "refund_ticket_rejected", "reason": "unknown_user"})
        error = "refund_amount: Input should be a valid integer"
        arguments = (
            {"user": "user1", "item_names": ["recent"], "refund_amount": 12},
            {"user": "user1234", "item_names": ["notebook"], "refund_amount": 12},
            {"user": "user1", "item_names": ["recent"], "refund_amount": "12"},
        )
        messages = [
            Message(
                "ai",
                tool_calls=[
                    _ticket_call("ok", arguments[0]),
                    _ticket_call("no", arguments[1]),
                    _ticket_call("bad", arguments[2]),
                ],
            ),
            _tool("issue_refund_ticket", "ok", success),
            _tool("issue_refund_ticket", "no", rejection),
            _tool("issue_refund_ticket", "bad", error, status="error"),
        ]

        evidence = extract_trace_evidence(messages)

        self.assertEqual([item["outcome"] for item in evidence], ["success", "business_rejection", "handled_error"])
        self.assertEqual([item["status"] for item in evidence], ["success", "success", "error"])
        self.assertEqual([item["content"] for item in evidence], [success, rejection, error])
        self.assertEqual([item["arguments"] for item in evidence], list(arguments))
        self.assertEqual([item["tool_call_id"] for item in evidence], ["ok", "no", "bad"])
        self.assertEqual([item["order"] for item in evidence], [0, 1, 2])
        self.assertTrue(all(item["matched"] for item in evidence))

    def test_d9_26_calculator_success_text_is_not_a_ticket(self):
        messages = [
            Message("human", content="what is the total?"),
            Message(
                "ai",
                tool_calls=[
                    {
                        "name": "calculate_right_refund",
                        "id": "calc-1",
                        "args": {"user": "user123", "items": ["book", "pen"]},
                    }
                ],
            ),
            _tool("calculate_right_refund", "calc-1", SUCCESS_23),
            Message("ai", content="The calculator finished.", text="The calculator finished."),
        ]
        seen = []

        def format_non_ticket(text):
            seen.append(text)
            return Answer(answer=text, conversation=False)

        result = bind_customer_answer(messages, format_non_ticket)
        evidence = extract_trace_evidence(messages)

        self.assertEqual(seen, ["The calculator finished."])
        self.assertEqual(result.answer, "The calculator finished.")
        self.assertNotIn(SUCCESS_PREFIX, result.answer)
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["name"], "calculate_right_refund")
        self.assertEqual(evidence[0]["content"], SUCCESS_23)
        self.assertEqual(evidence[0]["outcome"], "returned")

    def test_d9_27_malformed_ticket_content_is_not_success(self):
        contents = ("", "null", "[1, 2]", '{"issued": true}')
        for content in contents:
            messages = [
                Message("human", content="refund the book"),
                Message("ai", tool_calls=[_ticket_call("ticket-1", {"user": "user123", "item_names": ["book"], "refund_amount": 23})]),
                _tool("issue_refund_ticket", "ticket-1", content),
            ]

            def format_non_ticket(text, content=content):
                raise AssertionError(content)

            result = bind_customer_answer(messages, format_non_ticket)
            evidence = extract_trace_evidence(messages)
            self.assertIn("No refund ticket was issued.", result.answer)
            self.assertIn("did not confirm issuance", result.answer)
            self.assertNotIn(SUCCESS_PREFIX, result.answer)
            self.assertEqual(evidence[0]["content"], content)
            self.assertEqual(evidence[0]["status"], "success")
            self.assertEqual(evidence[0]["outcome"], "returned")
        issued = bind_customer_answer(
            [_tool("issue_refund_ticket", "ticket-1", '{"issued": true}')],
            format_non_ticket,
        )
        self.assertIn("the returned text was not a confirmed ticket result", issued.answer)

    def test_d9_28_error_and_later_result_stay_visible(self):
        error = "refund_amount: Input should be a valid integer"
        messages = [
            Message(
                "ai",
                tool_calls=[
                    _ticket_call("first", {"user": "user123", "item_names": ["book"], "refund_amount": "23"}),
                    _ticket_call("second", {"user": "user123", "item_names": ["book"], "refund_amount": 23}),
                ],
            ),
            _tool("issue_refund_ticket", "first", error, status="error"),
            _tool("issue_refund_ticket", "second", SUCCESS_23),
        ]

        evidence = extract_trace_evidence(messages)

        self.assertEqual([item["tool_call_id"] for item in evidence], ["first", "second"])
        self.assertEqual([item["outcome"] for item in evidence], ["handled_error", "success"])
        self.assertEqual(evidence[0]["content"], error)
        self.assertEqual(evidence[0]["status"], "error")
        self.assertEqual(evidence[1]["content"], SUCCESS_23)
        self.assertEqual(evidence[1]["status"], "success")
        self.assertNotEqual(evidence[0]["content"], evidence[1]["content"])

    def test_missing_and_unmatched_messages_are_not_invented(self):
        messages = [
            {"type": "tool", "name": "issue_refund_ticket", "tool_call_id": "early", "content": SUCCESS_23, "status": "success"},
            {
                "type": "ai",
                "tool_calls": [
                    {"name": "issue_refund_ticket", "id": "early"},
                    {"name": "get_today_date", "id": "open"},
                    "not-a-call",
                ],
            },
            {"type": "tool", "name": "get_user_purchase_history", "tool_call_id": "nobody", "content": {"status": "there was no username found"}},
        ]

        evidence = extract_trace_evidence(messages)

        self.assertEqual(evidence[0]["tool_call_id"], "early")
        self.assertEqual(evidence[0]["outcome"], "unmatched_result")
        self.assertEqual(evidence[0]["content"], SUCCESS_23)
        self.assertEqual(evidence[0]["status"], "success")
        self.assertFalse(evidence[0]["matched"])
        self.assertIsNone(evidence[0]["arguments"])
        self.assertEqual(evidence[1]["tool_call_id"], "early")
        self.assertEqual(evidence[1]["outcome"], "missing_result")
        self.assertIsNone(evidence[1]["content"])
        self.assertIsNone(evidence[1]["status"])
        self.assertIsNone(evidence[1]["arguments"])
        self.assertFalse(evidence[1]["result_observed"])
        self.assertEqual(evidence[2]["outcome"], "missing_result")
        self.assertIsNone(evidence[2]["content"])
        self.assertEqual(evidence[3]["outcome"], "malformed_call")
        self.assertIsNone(evidence[3]["content"])
        self.assertEqual(evidence[4]["tool_call_id"], "nobody")
        self.assertFalse(evidence[4]["matched"])
        self.assertIsNone(evidence[4]["arguments"])
        self.assertEqual(evidence[4]["content"], {"status": "there was no username found"})

    def test_d9_17_unknown_user_history_and_calculate_are_not_tickets(self):
        history = _tool_func(get_user_purchase_history)("user1234")
        calculated = _tool_func(calculate_right_refund)(
            "user1234",
            [PurchaseItem(name="book")],
        )
        self.assertEqual(history, UNKNOWN_USER_STATUS)
        self.assertEqual(calculated, UNKNOWN_USER_STATUS)
        self.assertNotIsInstance(history, str)
        self.assertNotIsInstance(calculated, str)

        messages = [
            Message("human", content="refund the book"),
            Message(
                "ai",
                tool_calls=[
                    {"name": "get_user_purchase_history", "id": "hist-1", "args": {"user": "user1234"}},
                    {
                        "name": "calculate_right_refund",
                        "id": "calc-1",
                        "args": {"user": "user1234", "items": ["book"]},
                    },
                ],
            ),
            _tool("get_user_purchase_history", "hist-1", history),
            _tool("calculate_right_refund", "calc-1", calculated),
            Message("ai", content="That username was not found.", text="That username was not found."),
        ]

        def format_non_ticket(text):
            return Answer(answer=text, conversation=True)

        result = bind_customer_answer(messages, format_non_ticket)
        evidence = extract_trace_evidence(messages)
        self.assertEqual(result.answer, "That username was not found.")
        self.assertNotIn(SUCCESS_PREFIX, result.answer)
        self.assertEqual([item["name"] for item in evidence], ["get_user_purchase_history", "calculate_right_refund"])
        self.assertEqual([item["content"] for item in evidence], [history, calculated])
        self.assertEqual([item["outcome"] for item in evidence], ["returned", "returned"])
        self.assertNotIn("success", [item["outcome"] for item in evidence])

    def test_confirmed_success_requires_a_matching_call(self):
        arguments = {"user": "user123", "item_names": ["book"], "refund_amount": 23}
        unmatched = extract_trace_evidence([
            {
                "type": "tool",
                "name": "issue_refund_ticket",
                "tool_call_id": "loose",
                "content": SUCCESS_23,
                "status": "success",
            }
        ])
        matched = extract_trace_evidence([
            Message("ai", tool_calls=[_ticket_call("ok", arguments)]),
            _tool("issue_refund_ticket", "ok", SUCCESS_23),
        ])
        errored = extract_trace_evidence([
            Message("ai", tool_calls=[_ticket_call("bad", arguments)]),
            _tool("issue_refund_ticket", "bad", SUCCESS_23, status="error"),
        ])

        self.assertEqual(unmatched[0]["outcome"], "unmatched_result")
        self.assertEqual(unmatched[0]["content"], SUCCESS_23)
        self.assertEqual(unmatched[0]["status"], "success")
        self.assertFalse(unmatched[0]["matched"])
        self.assertIsNone(unmatched[0]["arguments"])

        self.assertEqual(matched[0]["outcome"], "success")
        self.assertEqual(matched[0]["content"], SUCCESS_23)
        self.assertEqual(matched[0]["status"], "success")
        self.assertTrue(matched[0]["matched"])
        self.assertEqual(matched[0]["arguments"], arguments)

        self.assertEqual(errored[0]["outcome"], "handled_error")
        self.assertEqual(errored[0]["content"], SUCCESS_23)
        self.assertEqual(errored[0]["status"], "error")
        self.assertNotEqual(errored[0]["outcome"], "success")
        self.assertEqual(
            [item["outcome"] for item in (unmatched[0], matched[0], errored[0])].count("success"),
            1,
        )

    def test_error_status_is_not_reclassified_as_success(self):
        messages = [
            Message("ai", tool_calls=[_ticket_call("bad", {"refund_amount": 23})]),
            _tool("issue_refund_ticket", "bad", SUCCESS_23, status="error"),
        ]
        evidence = extract_trace_evidence(messages)
        self.assertEqual(evidence[0]["outcome"], "handled_error")
        self.assertEqual(evidence[0]["content"], SUCCESS_23)
        self.assertEqual(evidence[0]["status"], "error")

    def test_absent_status_is_not_filled_in(self):
        messages = [
            {"type": "ai", "tool_calls": [_ticket_call("ticket-1", {"user": "user123"})]},
            {"type": "tool", "name": "issue_refund_ticket", "tool_call_id": "ticket-1", "content": "pending"},
        ]
        evidence = extract_trace_evidence(messages)
        self.assertIsNone(evidence[0]["status"])
        self.assertEqual(evidence[0]["outcome"], "returned")
        self.assertEqual(evidence[0]["content"], "pending")

    def test_messages_must_be_a_message_sequence(self):
        with self.assertRaises(TypeError):
            extract_trace_evidence("issue_refund_ticket")


if __name__ == "__main__":
    unittest.main(verbosity=2)
