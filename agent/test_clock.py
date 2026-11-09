"""Offline tests for the evaluation agent clock.

Run from the repository root:

    python agent/test_clock.py

The default clock is the system date. Dataset v1 evaluation sets 2026-11-04.
This does not call the refund agent or a model API.
"""

from __future__ import annotations

import sys
import unittest
from datetime import date, datetime
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AGENT_DIR))

from clock import current_agent_date, use_agent_clock  # noqa: E402
from tools import decide_refund_ticket, get_today_date, issue_refund_ticket  # noqa: E402

REFERENCE = date(2026, 11, 4)
NOTEBOOK_PURCHASED = date(2026, 10, 6)
SUCCESS = "a refund ticket has been issued successfully with the amount of 12"


def _tool_func(tool):
    return getattr(tool, "func", tool)


class AgentClockTests(unittest.TestCase):
    def test_default_clock_follows_the_system_date(self):
        self.assertEqual(current_agent_date(), date.today())
        self.assertEqual(_tool_func(get_today_date)(), date.today().isoformat())
        result = decide_refund_ticket("user124", ["notebook"], 12)
        age = (date.today() - NOTEBOOK_PURCHASED).days
        if 0 <= age <= 30:
            self.assertEqual(result, SUCCESS)
        else:
            self.assertEqual(result["status"], "refund_ticket_rejected")
            self.assertEqual(result["reason"], "items_not_eligible")

    def test_dataset_reference_date_is_shared_by_the_date_tool_and_eligibility(self):
        with use_agent_clock(REFERENCE):
            self.assertEqual(current_agent_date(), REFERENCE)
            self.assertEqual(_tool_func(get_today_date)(), "2026-11-04")
            ticket = _tool_func(issue_refund_ticket)("user124", ["notebook"], 12)
            direct = decide_refund_ticket("user124", ["notebook"], 12)
            self.assertEqual(ticket, SUCCESS)
            self.assertEqual(direct, SUCCESS)
            lamp = decide_refund_ticket("user131", ["desk_lamp"], 28)
            self.assertEqual(lamp["reason"], "items_not_eligible")
        self.assertEqual(_tool_func(get_today_date)(), date.today().isoformat())
        self.assertEqual(current_agent_date(), date.today())

    def test_a_failed_evaluation_block_restores_the_system_date(self):
        with self.assertRaises(RuntimeError):
            with use_agent_clock(REFERENCE):
                raise RuntimeError("stop")
        self.assertEqual(current_agent_date(), date.today())

    def test_a_datetime_and_a_second_clock_are_rejected(self):
        with self.assertRaises(TypeError):
            with use_agent_clock(datetime(2026, 11, 4, 15, 0)):
                pass
        with use_agent_clock(REFERENCE):
            with self.assertRaises(RuntimeError):
                with use_agent_clock(REFERENCE):
                    pass
            self.assertEqual(_tool_func(get_today_date)(), "2026-11-04")
        self.assertEqual(current_agent_date(), date.today())


if __name__ == "__main__":
    unittest.main()
