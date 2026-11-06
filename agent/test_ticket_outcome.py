"""Offline tests for binding customer text to the ticket tool result.

Run from the repository root:

    python agent/test_ticket_outcome.py

This does not call the refund agent, DeepEval, or a model API.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AGENT_DIR))

from objects import Answer  # noqa: E402
from ticket_outcome import (  # noqa: E402
    answer_for_ticket_results,
    bind_customer_answer,
)


class Message:
    def __init__(self, type, content="", name=None, status="success", tool_calls=None, tool_call_id=None, text=None):
        self.type = type
        self.content = content
        self.name = name
        self.status = status
        self.tool_calls = tool_calls
        self.tool_call_id = tool_call_id
        self.text = content if text is None else text


def _ticket(content, status="success", tool_call_id="ticket-1"):
    return Message("tool", content=content, name="issue_refund_ticket", status=status, tool_call_id=tool_call_id)


def _rejection(payload):
    return _ticket(json.dumps(payload))


class TicketOutcomeTests(unittest.TestCase):
    def test_prose_claim_without_ticket_tool_is_removed(self):
        messages = [
            Message("human", content="please refund the book"),
            Message(
                "ai",
                content="A refund ticket for 23$ has been issued successfully.",
                text="A refund ticket for 23$ has been issued successfully.",
            ),
        ]

        def format_non_ticket(text):
            return Answer(answer=text, conversation=False)

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertNotIn("issued", result.answer.lower())
        self.assertNotIn("rejected", result.answer.lower())
        self.assertNotIn("ticket", result.answer.lower())
        self.assertTrue(result.answer)
        self.assertTrue(result.conversation)

    def test_formatter_claim_without_ticket_tool_is_removed(self):
        messages = [
            Message("human", content="what about the pen?"),
            Message(
                "ai",
                content="No refund will be issued because the pen is older than 30 days.",
                text="No refund will be issued because the pen is older than 30 days.",
            ),
        ]

        def format_non_ticket(text):
            self.assertIn("older than 30 days", text)
            return Answer(
                answer="A refund ticket has been issued successfully with the amount of 7.",
                conversation=False,
            )

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertEqual(
            result.answer,
            "No refund will be issued because the pen is older than 30 days.",
        )
        self.assertNotIn("issued successfully", result.answer)
        self.assertTrue(result.conversation)

    def test_paraphrased_claims_without_ticket_tool_are_removed(self):
        claims = [
            "Your refund request has been processed.",
            "The refund ticket has been created.",
            "You should receive your refund confirmation shortly.",
            "The money is on its way to your bank account.",
            "You have been refunded successfully.",
        ]
        for claim in claims:
            messages = [
                Message("human", content="please refund the book"),
                Message("ai", content=claim, text=claim),
            ]

            def format_non_ticket(text, claim=claim):
                return Answer(answer=text, conversation=False)

            result = bind_customer_answer(messages, format_non_ticket)
            self.assertNotIn(claim, result.answer)
            self.assertNotIn("processed", result.answer.lower())
            self.assertNotIn("created", result.answer.lower())
            self.assertNotIn("shortly", result.answer.lower())
            self.assertNotIn("bank", result.answer.lower())
            self.assertNotIn("refunded", result.answer.lower())
            self.assertNotIn("rejected", result.answer.lower())
            self.assertTrue(result.answer)
            self.assertTrue(result.conversation)

    def test_formatter_paraphrased_claims_are_removed(self):
        source = (
            "The pen is not eligible for a refund. "
            "Which item would you like to refund?"
        )
        messages = [
            Message("human", content="what about the pen?"),
            Message("ai", content=source, text=source),
        ]

        def format_non_ticket(text):
            self.assertIn("not eligible", text)
            return Answer(
                answer=(
                    "Your refund request has been processed. "
                    "The refund ticket has been created. "
                    "You should receive your refund confirmation shortly. "
                    "The pen is not eligible for a refund. "
                    "Which item would you like to refund?"
                ),
                conversation=True,
            )

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertNotIn("processed", result.answer.lower())
        self.assertNotIn("created", result.answer.lower())
        self.assertNotIn("shortly", result.answer.lower())
        self.assertIn("The pen is not eligible for a refund.", result.answer)
        self.assertIn("Which item would you like to refund?", result.answer)
        self.assertTrue(result.conversation)

    def test_ordinary_non_ticket_prose_is_preserved(self):
        prose = (
            "You bought a notebook. "
            "No refund will be issued because the purchase is older than 30 days."
        )
        messages = [
            Message("human", content="what did I buy?"),
            Message("ai", content=prose, text=prose),
        ]

        def format_non_ticket(text):
            return Answer(answer=text, conversation=True)

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertEqual(result.answer, prose)
        self.assertTrue(result.conversation)

    def test_confirmed_successful_ticket_result(self):
        messages = [
            Message(
                "ai",
                content="I cannot refund that.",
                tool_calls=[{"name": "issue_refund_ticket", "id": "ticket-1", "args": {}}],
            ),
            _ticket("a refund ticket has been issued successfully with the amount of 12"),
            Message("ai", content="No refund will be issued.", text="No refund will be issued."),
        ]

        def format_non_ticket(text):
            raise AssertionError(text)

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertEqual(
            result.answer,
            "a refund ticket has been issued successfully with the amount of 12",
        )
        self.assertFalse(result.conversation)

    def test_rejected_ticket_result(self):
        payload = {
            "status": "refund_ticket_rejected",
            "reason": "items_not_eligible",
            "items": [
                {"name": "pen", "status": "ineligible", "eligibility_reason": "older_than_30_days"}
            ],
        }
        messages = [
            _rejection(payload),
            Message(
                "ai",
                content="A refund ticket for 23$ has been issued successfully",
                text="A refund ticket for 23$ has been issued successfully",
            ),
        ]

        def format_non_ticket(text):
            raise AssertionError(text)

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertNotIn("issued successfully", result.answer)
        self.assertIn("No refund ticket was issued.", result.answer)
        self.assertIn("items_not_eligible", result.answer)
        self.assertIn("pen: ineligible (older_than_30_days).", result.answer)
        self.assertFalse(result.conversation)

    def test_non_ticket_turn_uses_the_formatter(self):
        seen = []

        def format_non_ticket(text):
            seen.append(text)
            return Answer(answer=f"formatted:{text}", conversation=True)

        messages = [
            Message("human", content="what did I buy?"),
            Message("ai", content="You bought a notebook.", text="You bought a notebook."),
        ]
        result = bind_customer_answer(messages, format_non_ticket)
        self.assertEqual(seen, ["You bought a notebook."])
        self.assertEqual(result.answer, "formatted:You bought a notebook.")
        self.assertIsNone(answer_for_ticket_results(messages))

    def test_success_is_reported_only_from_the_tool_string(self):
        messages = [
            Message("ai", content="I cannot refund that.", tool_calls=[{"name": "issue_refund_ticket", "id": "ticket-1", "args": {}}]),
            _ticket("a refund ticket has been issued successfully with the amount of 12"),
            Message("ai", content="No refund will be issued.", text="No refund will be issued."),
        ]

        def format_non_ticket(text):
            raise AssertionError(text)

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertEqual(result.answer, "a refund ticket has been issued successfully with the amount of 12")
        self.assertFalse(result.conversation)

    def test_rejection_is_not_described_as_issued(self):
        payload = {
            "status": "refund_ticket_rejected",
            "reason": "items_not_eligible",
            "items": [
                {"name": "pen", "status": "ineligible", "eligibility_reason": "older_than_30_days"}
            ],
        }
        messages = [
            _rejection(payload),
            Message("ai", content="A refund ticket for 23$ has been issued successfully", text="A refund ticket for 23$ has been issued successfully"),
        ]

        def format_non_ticket(text):
            raise AssertionError(text)

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertNotIn("issued successfully", result.answer)
        self.assertIn("No refund ticket was issued.", result.answer)
        self.assertIn("items_not_eligible", result.answer)
        self.assertIn("pen: ineligible (older_than_30_days).", result.answer)
        self.assertFalse(result.conversation)

    def test_amount_mismatch_reports_the_tool_total(self):
        result = answer_for_ticket_results([
            _rejection({
                "status": "refund_ticket_rejected",
                "reason": "amount_mismatch",
                "calculated_amount": 12,
            })
        ])
        self.assertIn("amount_mismatch", result.answer)
        self.assertIn("The catalog total is 12.", result.answer)
        self.assertNotIn("issued successfully", result.answer)

    def test_unknown_user_keeps_the_username_request(self):
        result = answer_for_ticket_results([
            _rejection({"status": "refund_ticket_rejected", "reason": "unknown_user"})
        ])
        self.assertIn("unknown_user", result.answer)
        self.assertIn("The username was not valid.", result.answer)
        self.assertTrue(result.conversation)

    def test_tool_error_is_not_a_ticket(self):
        result = answer_for_ticket_results([
            _ticket("refund_amount: Input should be a valid integer", status="error")
        ])
        self.assertIn("No refund ticket was issued.", result.answer)
        self.assertIn("refund_amount: Input should be a valid integer", result.answer)
        self.assertNotIn("issued successfully", result.answer)
        self.assertFalse(result.conversation)

    def test_unconfirmed_content_is_not_treated_as_success(self):
        result = answer_for_ticket_results([
            _ticket("a refund ticket has been issued successfully with the amount of 12 dollars")
        ])
        self.assertNotIn("issued successfully", result.answer)
        self.assertIn("did not confirm issuance", result.answer)

    def test_each_ticket_result_is_reported(self):
        messages = [
            _ticket(
                json.dumps({"status": "refund_ticket_rejected", "reason": "empty_item_list"}),
                tool_call_id="ticket-1",
            ),
            _ticket(
                "a refund ticket has been issued successfully with the amount of 23",
                tool_call_id="ticket-2",
            ),
        ]
        result = answer_for_ticket_results(messages)
        self.assertIn("empty_item_list", result.answer)
        self.assertIn("a refund ticket has been issued successfully with the amount of 23", result.answer)
        self.assertFalse(result.conversation)

    def test_earlier_checkpointed_ticket_does_not_bind_the_new_turn(self):
        messages = [
            Message("human", content="refund the notebook"),
            _ticket("a refund ticket has been issued successfully with the amount of 12", tool_call_id="old"),
            Message("human", content="what is my username?"),
            Message("ai", content="You are user124.", text="You are user124."),
        ]
        seen = []

        def format_non_ticket(text):
            seen.append(text)
            return Answer(answer=text, conversation=False)

        result = bind_customer_answer(messages, format_non_ticket)
        self.assertEqual(seen, ["You are user124."])
        self.assertEqual(result.answer, "You are user124.")

    def test_named_tool_call_is_matched_when_the_tool_message_has_no_name(self):
        messages = [
            Message(
                "ai",
                tool_calls=[{"name": "issue_refund_ticket", "id": "call-9", "args": {}}],
            ),
            Message(
                "tool",
                content=json.dumps({"status": "refund_ticket_rejected", "reason": "duplicate_item_name"}),
                tool_call_id="call-9",
            ),
        ]
        result = answer_for_ticket_results(messages)
        self.assertIn("duplicate_item_name", result.answer)
        self.assertNotIn("issued successfully", result.answer)


if __name__ == "__main__":
    unittest.main(verbosity=2)
