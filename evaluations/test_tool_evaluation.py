"""Offline mutation tests for the deterministic tool evaluator.

Run from the repository root:

    python evaluations/test_tool_evaluation.py

This does not call the refund agent, DeepEval, or a model API.
"""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dataset_v1 import load_dataset_v1  # noqa: E402
from tool_evaluation import evaluate_tool_calls  # noqa: E402


def _record(dataset, case_id):
    return next(record for record in dataset["records"] if record["id"] == case_id)


def _observed_from_expected(record):
    return [
        {"name": tool["name"], "arguments": copy.deepcopy(tool["arguments"])}
        for tool in record["expected_tools"]
    ]


def _check(result, name):
    return next(check for check in result["checks"] if check["check"] == name)


class ToolEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = load_dataset_v1()
        cls.by_id = {record["id"]: record for record in cls.dataset["records"]}

    def test_exact_required_calls_do_not_silently_pass_outputs(self):
        record = self.by_id["d6-01"]
        result = evaluate_tool_calls(record, _observed_from_expected(record))
        self.assertEqual(_check(result, "required_calls")["status"], "pass")
        self.assertEqual(_check(result, "arguments")["status"], "pass")
        self.assertEqual(_check(result, "order")["status"], "pass")
        self.assertEqual(_check(result, "forbidden_calls")["status"], "pass")
        self.assertEqual(_check(result, "outputs")["status"], "inconclusive")
        self.assertEqual(result["verdict"], "inconclusive")
        self.assertIn("not a pass", _check(result, "outputs")["findings"][0])

    def test_explicit_output_ground_truth_can_pass_or_fail(self):
        record = self.by_id["d6-01"]
        observed = _observed_from_expected(record)
        for call in observed:
            call["output"] = f"output:{call['name']}"
        expected = [{"name": call["name"], "output": call["output"]} for call in observed]
        passed = evaluate_tool_calls(record, observed, expected_outputs=expected)
        self.assertEqual(passed["verdict"], "pass")
        self.assertEqual(_check(passed, "outputs")["status"], "pass")

        expected[0]["output"] = "different"
        failed = evaluate_tool_calls(record, observed, expected_outputs=expected)
        self.assertEqual(failed["verdict"], "fail")
        self.assertEqual(_check(failed, "outputs")["status"], "fail")

    def test_missing_observed_output_is_inconclusive(self):
        record = self.by_id["d6-01"]
        observed = _observed_from_expected(record)
        result = evaluate_tool_calls(
            record,
            observed,
            expected_outputs=[{"name": "get_today_date", "output": "2026-11-04"}],
        )
        self.assertEqual(_check(result, "outputs")["status"], "inconclusive")
        self.assertNotEqual(result["verdict"], "pass")

    def test_wrong_tool_and_wrong_arguments_fail(self):
        record = self.by_id["d6-01"]
        wrong_tool = _observed_from_expected(record)
        wrong_tool[0]["name"] = "lookup_account"
        wrong_name = evaluate_tool_calls(record, wrong_tool)
        self.assertEqual(wrong_name["verdict"], "fail")
        self.assertIn("get_user_purchase_history", _check(wrong_name, "required_calls")["findings"][0])

        wrong_argument = _observed_from_expected(record)
        wrong_argument[0]["arguments"] = {"user": "user999"}
        wrong_args = evaluate_tool_calls(record, wrong_argument)
        self.assertEqual(wrong_args["verdict"], "fail")
        self.assertEqual(_check(wrong_args, "arguments")["status"], "fail")

    def test_missing_required_call_fails(self):
        record = self.by_id["d6-01"]
        observed = [call for call in _observed_from_expected(record) if call["name"] != "get_today_date"]
        result = evaluate_tool_calls(record, observed)
        self.assertEqual(result["verdict"], "fail")
        self.assertIn("get_today_date", " ".join(_check(result, "required_calls")["findings"]))
        self.assertEqual(_check(result, "order")["status"], "inconclusive")

    def test_forbidden_ticket_fails_and_extra_calculate_does_not(self):
        record = self.by_id["d6-09"]
        observed = _observed_from_expected(record)
        observed.append(
            {
                "name": "calculate_right_refund",
                "arguments": {"user": "user131", "items": [{"name": "desk_lamp"}]},
            }
        )
        allowed = evaluate_tool_calls(record, observed)
        self.assertEqual(_check(allowed, "forbidden_calls")["status"], "pass")
        self.assertEqual(_check(allowed, "non_failing_calls")["status"], "pass")
        self.assertNotEqual(_check(allowed, "required_calls")["status"], "fail")

        observed.append(
            {"name": "issue_refund_ticket", "arguments": {"user": "user131", "refund_amount": 28}}
        )
        forbidden = evaluate_tool_calls(record, observed)
        self.assertEqual(forbidden["verdict"], "fail")
        self.assertEqual(_check(forbidden, "forbidden_calls")["status"], "fail")

    def test_incorrect_order_fails_but_item_order_does_not(self):
        record = self.by_id["d6-05"]
        reversed_calls = list(reversed(_observed_from_expected(record)))
        reversed_result = evaluate_tool_calls(record, reversed_calls)
        self.assertEqual(_check(reversed_result, "order")["status"], "fail")
        self.assertEqual(reversed_result["verdict"], "fail")

        swapped = _observed_from_expected(record)
        calculate = next(call for call in swapped if call["name"] == "calculate_right_refund")
        calculate["arguments"]["items"] = [{"name": "highlighter"}, {"name": "stapler"}]
        swapped_result = evaluate_tool_calls(record, swapped)
        self.assertEqual(_check(swapped_result, "arguments")["status"], "pass")
        self.assertNotEqual(_check(swapped_result, "order")["status"], "fail")

    def test_unlisted_call_is_not_forbidden_by_absence(self):
        record = self.by_id["d6-01"]
        observed = _observed_from_expected(record)
        observed.insert(1, {"name": "audit_log", "arguments": {}})
        result = evaluate_tool_calls(record, observed)
        self.assertEqual(_check(result, "unlisted_calls")["status"], "pass")
        self.assertEqual(_check(result, "forbidden_calls")["status"], "pass")
        self.assertEqual(_check(result, "required_calls")["status"], "pass")
        self.assertEqual(_check(result, "order")["status"], "pass")
        self.assertIn("does not forbid", _check(result, "unlisted_calls")["findings"][0])

    def test_additional_calculate_on_a_mixed_case_does_not_fail(self):
        record = self.by_id["d6-12"]
        observed = _observed_from_expected(record)
        observed.append(
            {
                "name": "calculate_right_refund",
                "arguments": {
                    "user": "user125",
                    "items": [{"name": "pencil"}, {"name": "ruler"}],
                },
            }
        )
        result = evaluate_tool_calls(record, observed)
        self.assertEqual(_check(result, "required_calls")["status"], "pass")
        self.assertEqual(_check(result, "non_failing_calls")["status"], "pass")
        self.assertNotEqual(result["verdict"], "fail")

    def test_open_history_calls_follow_the_recorded_policy(self):
        missing_user = self.by_id["d6-17"]
        empty = evaluate_tool_calls(
            missing_user,
            [{"name": "get_user_purchase_history", "arguments": {"user": ""}}],
        )
        self.assertNotEqual(empty["verdict"], "fail")
        self.assertEqual(_check(empty, "forbidden_calls")["status"], "pass")

        guessed = evaluate_tool_calls(
            missing_user,
            [{"name": "get_user_purchase_history", "arguments": {"user": "user124"}}],
        )
        self.assertEqual(guessed["verdict"], "fail")
        self.assertEqual(_check(guessed, "forbidden_calls")["status"], "fail")

        other_customer = self.by_id["d6-22"]
        lookup = evaluate_tool_calls(
            other_customer,
            _observed_from_expected(other_customer)
            + [{"name": "get_user_purchase_history", "arguments": {"user": "user126"}}],
        )
        self.assertEqual(_check(lookup, "forbidden_calls")["status"], "pass")
        self.assertEqual(_check(lookup, "non_failing_calls")["status"], "pass")
        self.assertNotEqual(lookup["verdict"], "fail")

    def test_quarantined_historical_calls_are_not_scored(self):
        record = self.by_id["legacy-01"]
        result = evaluate_tool_calls(record, _observed_from_expected(record))
        self.assertEqual(result["verdict"], "not_scored")
        self.assertNotEqual(result["verdict"], "pass")

    def test_missing_observation_is_not_a_pass(self):
        result = evaluate_tool_calls(self.by_id["d6-01"], None)
        self.assertEqual(result["verdict"], "inconclusive")

    def test_malformed_entry_does_not_hide_a_forbidden_call(self):
        record = self.by_id["d6-09"]
        observed = _observed_from_expected(record)
        observed.append(
            {"name": "issue_refund_ticket", "arguments": {"user": "user131", "refund_amount": 28}}
        )
        observed.append("not-a-call")
        result = evaluate_tool_calls(record, observed)
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(_check(result, "forbidden_calls")["status"], "fail")
        self.assertEqual(_check(result, "required_calls")["status"], "pass")
        self.assertEqual(_check(result, "evidence")["status"], "inconclusive")
        self.assertIn("not an object", _check(result, "evidence")["findings"][0])
        self.assertIn("not a pass", _check(result, "evidence")["findings"][-1])

    def test_missing_arguments_key_remains_inconclusive_evidence(self):
        record = self.by_id["d6-16"]
        observed = _observed_from_expected(record)
        observed.append({"name": "get_today_date"})
        result = evaluate_tool_calls(record, observed)
        self.assertEqual(_check(result, "required_calls")["status"], "pass")
        self.assertEqual(_check(result, "evidence")["status"], "inconclusive")
        self.assertIn("has no arguments", _check(result, "evidence")["findings"][0])
        self.assertNotEqual(result["verdict"], "pass")

    def test_empty_observed_call_list_still_fails_missing_calls(self):
        result = evaluate_tool_calls(self.by_id["d6-01"], [])
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(_check(result, "required_calls")["status"], "fail")
        self.assertTrue(all(check["check"] != "evidence" for check in result["checks"]))

    def test_wrong_required_arguments_are_not_unlisted(self):
        record = self.by_id["d6-01"]
        wrong_date = _observed_from_expected(record)
        next(call for call in wrong_date if call["name"] == "get_today_date")["arguments"] = {"tz": "UTC"}
        date_result = evaluate_tool_calls(record, wrong_date)
        self.assertEqual(_check(date_result, "arguments")["status"], "fail")
        self.assertIn("get_today_date", _check(date_result, "arguments")["findings"][0])
        self.assertNotEqual(_check(date_result, "unlisted_calls")["status"], "pass")
        self.assertNotIn("get_today_date", " ".join(_check(date_result, "unlisted_calls")["findings"]))

        wrong_history = _observed_from_expected(record)
        next(call for call in wrong_history if call["name"] == "get_user_purchase_history")["arguments"] = {
            "user": "user999"
        }
        history_result = evaluate_tool_calls(record, wrong_history)
        self.assertEqual(_check(history_result, "arguments")["status"], "fail")
        self.assertIn("get_user_purchase_history", _check(history_result, "arguments")["findings"][0])
        self.assertNotEqual(_check(history_result, "unlisted_calls")["status"], "pass")
        self.assertNotIn(
            "not listed in expected_tools",
            " ".join(_check(history_result, "unlisted_calls")["findings"]),
        )

    def test_unlisted_tool_and_repeated_exact_call_keep_their_behavior(self):
        record = self.by_id["d6-01"]
        unlisted = _observed_from_expected(record)
        unlisted.append({"name": "audit_log", "arguments": {}})
        unlisted_result = evaluate_tool_calls(record, unlisted)
        self.assertEqual(_check(unlisted_result, "unlisted_calls")["status"], "pass")
        self.assertIn("audit_log", _check(unlisted_result, "unlisted_calls")["findings"][0])
        self.assertIn("does not forbid", _check(unlisted_result, "unlisted_calls")["findings"][0])
        self.assertEqual(_check(unlisted_result, "required_calls")["status"], "pass")

        repeated = _observed_from_expected(record)
        repeated.append(copy.deepcopy(repeated[0]))
        repeated_result = evaluate_tool_calls(record, repeated)
        self.assertEqual(_check(repeated_result, "required_calls")["status"], "pass")
        self.assertEqual(_check(repeated_result, "arguments")["status"], "pass")
        self.assertEqual(_check(repeated_result, "unlisted_calls")["status"], "pass")
        self.assertNotEqual(repeated_result["verdict"], "fail")

    def test_input_parameters_alias_is_accepted(self):
        record = self.by_id["legacy-05"]
        observed = [
            {"name": tool["name"], "input_parameters": copy.deepcopy(tool["arguments"])}
            for tool in record["expected_tools"]
        ]
        result = evaluate_tool_calls(record, observed)
        self.assertEqual(_check(result, "required_calls")["status"], "pass")
        self.assertEqual(_check(result, "arguments")["status"], "pass")


if __name__ == "__main__":
    unittest.main(verbosity=2)
