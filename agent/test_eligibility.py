"""Offline tests for the refund eligibility helper.

Run from the repository root:

    python agent/test_eligibility.py

This does not call the refund agent, DeepEval, or a model API.
"""

from __future__ import annotations

import sys
import unittest
from datetime import date, datetime
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AGENT_DIR))

from eligibility import (  # noqa: E402
    ELIGIBLE,
    INELIGIBLE,
    NOT_EVALUATED,
    evaluate_refund_eligibility,
    parse_catalog_date,
)
from objects import PurchaseItem  # noqa: E402
from tools import calculate_right_refund, get_today_date  # noqa: E402

REFERENCE = date(2026, 11, 4)


def _row(result, name):
    return next(purchase for purchase in result["purchases"] if purchase["name"] == name)


def _tool_func(tool):
    return getattr(tool, "func", tool)


class RefundEligibilityTests(unittest.TestCase):
    def test_catalog_dates_parse_without_zero_padding(self):
        self.assertEqual(parse_catalog_date("2026-10-5"), date(2026, 10, 5))
        self.assertEqual(parse_catalog_date("2026-9-24"), date(2026, 9, 24))
        self.assertIsNone(parse_catalog_date("2026-02-31"))

    def test_ages_29_30_and_31_use_the_injected_date(self):
        notebook = evaluate_refund_eligibility("user124", ["notebook"], reference_date=REFERENCE)
        book = evaluate_refund_eligibility("user123", ["book"], reference_date=REFERENCE)
        lamp = evaluate_refund_eligibility("user131", ["desk_lamp"], reference_date=REFERENCE)

        notebook_row = _row(notebook, "notebook")
        book_row = _row(book, "book")
        lamp_row = _row(lamp, "desk_lamp")

        self.assertEqual(notebook_row["purchase_date"], "2026-10-6")
        self.assertEqual(notebook_row["age_days"], 29)
        self.assertEqual(notebook_row["status"], ELIGIBLE)

        self.assertEqual(book_row["purchase_date"], "2026-10-5")
        self.assertEqual(book_row["age_days"], 30)
        self.assertEqual(book_row["status"], ELIGIBLE)
        self.assertEqual(book_row["reason"], "exactly_30_days")
        self.assertEqual(book_row["price"], 23)

        self.assertEqual(lamp_row["purchase_date"], "2026-10-4")
        self.assertEqual(lamp_row["age_days"], 31)
        self.assertEqual(lamp_row["status"], INELIGIBLE)
        self.assertEqual(lamp_row["reason"], "older_than_30_days")

    def test_unpadded_ruler_date_is_older_than_30_days(self):
        result = evaluate_refund_eligibility("user125", ["ruler"], reference_date=REFERENCE)
        row = _row(result, "ruler")
        self.assertEqual(row["purchase_date"], "2026-9-24")
        self.assertEqual(row["age_days"], 41)
        self.assertEqual(row["status"], INELIGIBLE)

    def test_future_dated_purchase_is_ineligible(self):
        catalog = {
            "user1": {
                "widget": {"price": 4, "date": "2026-11-5"},
                "same_day": {"price": 1, "date": "2026-11-4"},
            }
        }
        result = evaluate_refund_eligibility(
            "user1",
            ["widget", "same_day"],
            reference_date=REFERENCE,
            catalog=catalog,
        )
        future = _row(result, "widget")
        current = _row(result, "same_day")
        self.assertEqual(future["status"], INELIGIBLE)
        self.assertEqual(future["reason"], "future_dated")
        self.assertLess(future["age_days"], 0)
        self.assertEqual(current["age_days"], 0)
        self.assertEqual(current["status"], ELIGIBLE)

    def test_ownership_is_exact_for_the_supplied_user(self):
        owned = evaluate_refund_eligibility("user124", ["notebook"], reference_date=REFERENCE)
        other_customer = evaluate_refund_eligibility("user123", ["notebook"], reference_date=REFERENCE)
        self.assertEqual(_row(owned, "notebook")["status"], ELIGIBLE)
        self.assertEqual(_row(owned, "notebook")["price"], 12)
        other = _row(other_customer, "notebook")
        self.assertTrue(other_customer["user_found"])
        self.assertEqual(other["status"], INELIGIBLE)
        self.assertEqual(other["reason"], "not_owned")
        self.assertIsNone(other["price"])

    def test_unknown_user_and_unknown_purchase_are_not_eligible(self):
        unknown_user = evaluate_refund_eligibility("user1234", ["notebook"], reference_date=REFERENCE)
        self.assertFalse(unknown_user["user_found"])
        self.assertEqual(_row(unknown_user, "notebook")["status"], NOT_EVALUATED)
        self.assertEqual(_row(unknown_user, "notebook")["reason"], "unknown_user")

        unknown_item = evaluate_refund_eligibility("user123", ["sneakers"], reference_date=REFERENCE)
        self.assertTrue(unknown_item["user_found"])
        row = _row(unknown_item, "sneakers")
        self.assertEqual(row["status"], INELIGIBLE)
        self.assertEqual(row["reason"], "not_owned")

    def test_mixed_list_keeps_each_purchase_distinct(self):
        catalog = {
            "user1": {
                "recent": {"price": 10, "date": "2026-10-6"},
                "boundary": {"price": 23, "date": "2026-10-5"},
                "old": {"price": 7, "date": "2026-10-4"},
                "future": {"price": 4, "date": "2026-11-5"},
            }
        }
        result = evaluate_refund_eligibility(
            "user1",
            ["recent", "boundary", "old", "future", "missing"],
            reference_date=REFERENCE,
            catalog=catalog,
        )
        self.assertEqual(
            [purchase["status"] for purchase in result["purchases"]],
            [ELIGIBLE, ELIGIBLE, INELIGIBLE, INELIGIBLE, INELIGIBLE],
        )
        self.assertEqual(
            [purchase["reason"] for purchase in result["purchases"]],
            [
                "fewer_than_30_days",
                "exactly_30_days",
                "older_than_30_days",
                "future_dated",
                "not_owned",
            ],
        )
        self.assertEqual(result["reference_date"], "2026-11-04")

    def test_datetime_reference_date_is_rejected(self):
        with self.assertRaises(TypeError):
            evaluate_refund_eligibility(
                "user124",
                ["notebook"],
                reference_date=datetime(2026, 11, 4, 15, 0),
            )

    def test_live_date_tool_and_calculator_are_unchanged(self):
        source = (AGENT_DIR / "tools.py").read_text(encoding="utf-8")
        clock_source = (AGENT_DIR / "clock.py").read_text(encoding="utf-8")
        calculator = source.split("def calculate_right_refund", 1)[1].split("\ndef decide_refund_ticket", 1)[0]
        self.assertIn("return current_agent_date().isoformat()", source)
        self.assertIn("return date.today()", clock_source)
        self.assertNotIn("2026-11-04", source)
        self.assertNotIn("evaluate_refund_eligibility", calculator)
        self.assertNotIn("date", calculator)
        self.assertEqual(_tool_func(get_today_date)(), date.today().isoformat())

        book_and_pen = _tool_func(calculate_right_refund)(
            "user123",
            [PurchaseItem(name="book"), PurchaseItem(name="pen")],
        )
        self.assertEqual(book_and_pen, "the value of the refund is: 30")


if __name__ == "__main__":
    unittest.main(verbosity=2)
