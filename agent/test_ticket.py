"""Offline tests for secure refund-ticket issuance.

Run from the repository root:

    python agent/test_ticket.py

This does not call the refund agent, DeepEval, or a model API.
"""

from __future__ import annotations

import inspect
import sys
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

AGENT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AGENT_DIR))

from objects import PurchaseItem  # noqa: E402
from prompts import agent_system_prompt  # noqa: E402
from tools import (  # noqa: E402
    calculate_right_refund,
    decide_refund_ticket,
    get_today_date,
    issue_refund_ticket,
)

REFERENCE = date(2026, 11, 4)
CATALOG = {
    "user1": {
        "recent": {"price": 12, "date": "2026-10-6"},
        "boundary": {"price": 23, "date": "2026-10-5"},
        "old": {"price": 7, "date": "2026-10-4"},
        "future": {"price": 4, "date": "2026-11-5"},
    }
}


def _issue(user, item_names, refund_amount, catalog=CATALOG):
    return decide_refund_ticket(
        user,
        item_names,
        refund_amount,
        reference_date=REFERENCE,
        catalog=catalog,
    )


def _tool_func(tool):
    return getattr(tool, "func", tool)


class RefundTicketTests(unittest.TestCase):
    def test_valid_eligible_refund_uses_catalog_prices(self):
        one = _issue("user1", ["recent"], 12)
        both = _issue("user1", ["recent", "boundary"], 35)
        self.assertEqual(one, "a refund ticket has been issued successfully with the amount of 12")
        self.assertEqual(both, "a refund ticket has been issued successfully with the amount of 35")

    def test_exactly_30_days_is_eligible(self):
        result = _issue("user1", ["boundary"], 23)
        self.assertEqual(result, "a refund ticket has been issued successfully with the amount of 23")

    def test_unknown_user_is_rejected(self):
        result = _issue("user1234", ["recent"], 12)
        self.assertEqual(result["status"], "refund_ticket_rejected")
        self.assertEqual(result["reason"], "unknown_user")

    def test_empty_item_list_is_rejected(self):
        result = _issue("user1", [], 0)
        self.assertEqual(result["reason"], "empty_item_list")

    def test_item_not_owned_rejects_the_request(self):
        result = _issue("user1", ["notebook"], 12)
        self.assertEqual(result["reason"], "items_not_eligible")
        self.assertEqual(result["items"][0]["eligibility_reason"], "not_owned")

    def test_purchase_older_than_30_days_is_rejected(self):
        result = _issue("user1", ["old"], 7)
        self.assertEqual(result["reason"], "items_not_eligible")
        self.assertEqual(result["items"][0]["eligibility_reason"], "older_than_30_days")

    def test_future_dated_purchase_is_rejected(self):
        result = _issue("user1", ["future"], 4)
        self.assertEqual(result["reason"], "items_not_eligible")
        self.assertEqual(result["items"][0]["eligibility_reason"], "future_dated")

    def test_mixed_eligible_and_ineligible_items_reject_the_whole_request(self):
        result = _issue("user1", ["recent", "old"], 12)
        self.assertEqual(result["reason"], "items_not_eligible")
        self.assertEqual(
            [item["name"] for item in result["items"]],
            ["old"],
        )
        self.assertNotIsInstance(result, str)

    def test_incorrect_amount_is_rejected(self):
        result = _issue("user1", ["recent"], 13)
        self.assertEqual(result["reason"], "amount_mismatch")
        self.assertEqual(result["calculated_amount"], 12)

    def test_negative_and_float_amounts_are_rejected(self):
        negative = _issue("user1", ["recent"], -1)
        floating = _issue("user1", ["recent"], 12.0)
        self.assertEqual(negative["reason"], "invalid_arguments")
        self.assertEqual(negative["detail"], "refund_amount")
        self.assertEqual(floating["reason"], "invalid_arguments")
        self.assertEqual(floating["detail"], "refund_amount")
        self.assertNotIsInstance(negative, str)
        self.assertNotIsInstance(floating, str)

    def test_datetime_reference_date_is_rejected(self):
        result = decide_refund_ticket(
            "user1",
            ["recent"],
            12,
            reference_date=datetime(2026, 11, 4, 15, 0),
            catalog=CATALOG,
        )
        self.assertEqual(result["reason"], "invalid_arguments")
        self.assertEqual(result["detail"], "reference_date")
        self.assertNotIsInstance(result, str)

    def test_malformed_arguments_are_rejected(self):
        self.assertEqual(_issue("user1", "recent", 12)["reason"], "invalid_arguments")
        self.assertEqual(_issue("user1", ["recent"], "12")["reason"], "invalid_arguments")
        self.assertEqual(_issue("user1", ["recent"], True)["reason"], "invalid_arguments")
        self.assertEqual(_issue("user1", [""], 12)["reason"], "invalid_arguments")
        self.assertEqual(decide_refund_ticket(None, ["recent"], 12)["detail"], "user")

    def test_duplicate_names_fail_closed(self):
        result = _issue("user1", ["recent", "recent"], 12)
        self.assertEqual(result["reason"], "duplicate_item_name")
        different_case = _issue("user1", ["recent", "Recent"], 12)
        self.assertEqual(different_case["reason"], "items_not_eligible")
        self.assertEqual(different_case["items"][0]["name"], "Recent")

    def test_unresolved_eligibility_is_rejected(self):
        unresolved = {
            "user_found": True,
            "purchases": [
                {"name": "boundary", "status": "unresolved", "reason": "exactly_30_days", "price": 23}
            ],
        }
        with patch("tools.evaluate_refund_eligibility", return_value=unresolved):
            result = decide_refund_ticket(
                "user1",
                ["boundary"],
                23,
                reference_date=REFERENCE,
                catalog=CATALOG,
            )
        self.assertEqual(result["reason"], "items_not_eligible")
        self.assertEqual(result["items"][0]["status"], "unresolved")

    def test_public_tool_contract_and_existing_tools_stay_compatible(self):
        public = _tool_func(issue_refund_ticket)
        self.assertEqual(
            list(inspect.signature(public).parameters),
            ["user", "item_names", "refund_amount"],
        )
        self.assertIn("item_names must contain only those explicitly requested names", agent_system_prompt)
        self.assertIn("issue_refund_ticket(user, item_names, refund_amount)", agent_system_prompt)
        source = (AGENT_DIR / "tools.py").read_text(encoding="utf-8")
        clock_source = (AGENT_DIR / "clock.py").read_text(encoding="utf-8")
        self.assertIn("current_agent_date()", source)
        self.assertIn("return date.today()", clock_source)
        self.assertNotIn("2026-11-04", source)
        self.assertEqual(_tool_func(get_today_date)(), date.today().isoformat())
        summed = _tool_func(calculate_right_refund)(
            "user123",
            [PurchaseItem(name="book"), PurchaseItem(name="pen")],
        )
        self.assertEqual(summed, "the value of the refund is: 30")


if __name__ == "__main__":
    unittest.main(verbosity=2)
