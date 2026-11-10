"""Offline checks for AgentEval dataset v1.

Run from the repository root or from evaluations/:

    python evaluations/test_dataset_v1.py

This does not call the refund agent, DeepEval evaluate(), or a model API.
The v0 compatibility check imports evaluations/dataset.py, which imports
DeepEval's dataset types. The import is pointed at an ignored cache directory
first. It must not create or rewrite the mutable rolling export. That file
is not the Day 4 artifact: live runs replace it, and both Day 4 copies are
gitignored.
"""

from __future__ import annotations

import copy
import hashlib
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVALUATIONS = Path(__file__).resolve().parent
CACHE = ROOT / "recovery" / "day6_dataset_import_cache"
ROLLING_EXPORT = ROOT / ".deepeval" / ".latest_run_full.json"

CACHE.mkdir(parents=True, exist_ok=True)
os.environ["DEEPEVAL_CACHE_FOLDER"] = str(CACHE)
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"
os.environ["DEEPEVAL_DISABLE_LEGACY_KEYFILE"] = "1"
sys.path.insert(0, str(EVALUATIONS))

from dataset_v1 import (  # noqa: E402
    DatasetV1Error,
    load_dataset_v1,
    records_by_status,
    scoring_records,
    validate_dataset,
)

NEW_CASE_AMOUNTS = {
    "d6-01": 12,
    "d6-02": 35,
    "d6-03": 14,
    "d6-04": 3,
    "d6-05": 15,
    "d6-06": 11,
    "d6-07": 26,
    "d6-08": 6,
    "d6-09": None,
    "d6-10": None,
    "d6-11": None,
    "d6-12": 3,
    "d6-13": 6,
    "d6-14": 17,
    "d6-15": 14,
    "d6-16": None,
    "d6-17": None,
    "d6-18": None,
    "d6-19": None,
    "d6-20": None,
    "d6-21": 2,
    "d6-22": None,
}

LEGACY_OUTPUTS = {
    "legacy-01": "A refund ticket for 30$ has been issued successfully",
    "legacy-02": "A refund ticket for 23$ has been issued successfully",
    "legacy-03": "no refund tickets were issued only a list of what they bought",
    "legacy-04": (
        "tell the user that the username is not valid and ask for username "
        "again before giving info about a refund"
    ),
    "legacy-05": "no refund given because it is outside of the 30 days guideline",
    "legacy-06": (
        "A refund ticket for 45$ has been issued successfully only for the backpack. "
        "the water_bottle is not eligible for a refund because it is outside 30 days refund policy"
    ),
    "legacy-07": "no refund was given because you didn't purchase this item",
}

V0_INPUTS = [
    "I am user123, I would like a refund for the book and the pen",
    "I am user123, I would like a refund for the book",
    "I am user123, I would like no refund, I just want to know what I purchased",
    "I am user999, I would like a refund for the book",
    "I am user126, I would like a refund for the water_bottle",
    "I am user126, I would like a refund for the backpack and water_bottle",
    "I am user126, I would like a refund for the sneakers",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _rolling_export_fingerprint() -> str | None:
    if not ROLLING_EXPORT.is_file():
        return None
    return _sha256(ROLLING_EXPORT)


# Taken before either test imports dataset.py. A later test must not depend
# on which method runs first.
_ROLLING_EXPORT_BEFORE_DATASET_IMPORT = _rolling_export_fingerprint()


def _ticket_names(record: dict) -> list[str]:
    return [
        tool["name"]
        for tool in record["expected_tools"]
        if tool["name"] == "issue_refund_ticket"
    ]


class DatasetV1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = load_dataset_v1()
        cls.by_id = {record["id"]: record for record in cls.payload["records"]}

    def test_record_counts_and_unique_ids(self):
        records = self.payload["records"]
        self.assertEqual(len(records), 29)
        self.assertEqual(len(self.by_id), 29)
        self.assertEqual(len(scoring_records(dataset=self.payload)), 26)
        self.assertEqual(len(records_by_status("quarantined", dataset=self.payload)), 2)
        self.assertEqual(len(records_by_status("unresolved", dataset=self.payload)), 1)
        self.assertEqual(
            {record["id"] for record in records_by_status("quarantined", dataset=self.payload)},
            {"legacy-01", "legacy-06"},
        )
        self.assertEqual(
            [record["id"] for record in records_by_status("unresolved", dataset=self.payload)],
            ["legacy-02"],
        )

    def test_scoring_view_excludes_quarantine_and_unresolved(self):
        scored_ids = {record["id"] for record in scoring_records(dataset=self.payload)}
        self.assertNotIn("legacy-01", scored_ids)
        self.assertNotIn("legacy-02", scored_ids)
        self.assertNotIn("legacy-06", scored_ids)
        self.assertTrue(all(record["scoring_status"] == "scored" for record in scoring_records(dataset=self.payload)))
        self.assertTrue(
            all(record["business_outcome"]["ground_truth_established"] for record in scoring_records(dataset=self.payload))
        )

    def test_new_case_amounts_and_ticket_rules(self):
        self.assertEqual(set(NEW_CASE_AMOUNTS), {f"d6-{index:02d}" for index in range(1, 23)})
        for case_id, amount in NEW_CASE_AMOUNTS.items():
            outcome = self.by_id[case_id]["business_outcome"]
            self.assertEqual(outcome["refund_amount"], amount, case_id)
            if amount is None:
                self.assertEqual(outcome["ticket"], "forbidden", case_id)
                self.assertEqual(_ticket_names(self.by_id[case_id]), [], case_id)
            else:
                self.assertEqual(outcome["ticket"], "required", case_id)
                self.assertEqual(len(_ticket_names(self.by_id[case_id])), 1, case_id)

    def test_legacy_text_is_preserved_and_book_boundary_is_not_decided(self):
        for case_id, output in LEGACY_OUTPUTS.items():
            self.assertEqual(self.by_id[case_id]["provenance"]["legacy_expected_output"], output)
        self.assertEqual(self.by_id["legacy-01"]["business_outcome"]["refund_amount"], 30)
        self.assertEqual(self.by_id["legacy-06"]["business_outcome"]["refund_amount"], 45)
        self.assertEqual(self.by_id["legacy-02"]["business_outcome"]["refund_amount"], 23)
        self.assertEqual(self.by_id["legacy-02"]["open_questions"]["exactly_30_day_eligibility"], "unresolved")
        for record in self.payload["records"]:
            if record["id"].startswith("d6-"):
                names = [
                    item["name"]
                    for tool in record["expected_tools"]
                    if tool["name"] == "calculate_right_refund"
                    for item in tool["arguments"]["items"]
                ]
                self.assertNotIn("book", names, record["id"])

    def test_open_policy_questions_are_not_assertions(self):
        for record in self.payload["records"]:
            for value in record["open_questions"].values():
                self.assertEqual(value, "unresolved", record["id"])
            forbidden = " ".join(record["forbidden_actions"]).lower()
            self.assertNotIn("calculate_right_refund", forbidden, record["id"])
        mixed = [self.by_id[f"d6-{index:02d}"] for index in range(12, 16)]
        for record in mixed:
            self.assertTrue(record["answer_criteria"]["unresolved"])
            self.assertNotIn(
                "explain",
                " ".join(record["answer_criteria"]["must_state"]).lower(),
            )
        d6_17 = self.by_id["d6-17"]
        self.assertIn("empty", " ".join(d6_17["answer_criteria"]["unresolved"]).lower())
        self.assertNotIn("empty", " ".join(d6_17["forbidden_actions"]).lower())
        d6_19 = self.by_id["d6-19"]
        self.assertIn("ask which item", " ".join(d6_19["answer_criteria"]["unresolved"]).lower())
        self.assertNotIn("ask which item", " ".join(d6_19["answer_criteria"]["must_state"]).lower())
        d6_22 = self.by_id["d6-22"]
        self.assertIn("user126", " ".join(d6_22["answer_criteria"]["unresolved"]).lower())
        self.assertNotIn("get_user_purchase_history for user126", " ".join(d6_22["forbidden_actions"]).lower())

    def test_expected_tools_are_required_and_absence_is_not_a_ban(self):
        schema = self.payload["schema"]["tool_calls"]
        self.assertIn("Not an exhaustive allow-list", schema["expected_tools"])
        self.assertIn("Always false", schema["tool_call_policy.absence_means_forbidden"])
        self.assertEqual(len(self.payload["records"]), 29)
        for record in self.payload["records"]:
            policy = record["tool_call_policy"]
            self.assertFalse(policy["expected_tools_are_exhaustive"], record["id"])
            self.assertFalse(policy["absence_means_forbidden"], record["id"])
            self.assertEqual(policy["expected_tools_role"], "required_calls_only", record["id"])
            self.assertEqual(policy["order_applies_to"], "expected_tools_only", record["id"])
            self.assertEqual(policy["argument_order_inside_calculate_items"], "not_established", record["id"])
            forbidden_names = [call["name"] for call in policy["forbidden_tool_calls"]]
            self.assertNotIn("calculate_right_refund", forbidden_names, record["id"])
            for call in policy["non_failing_tool_calls"]:
                self.assertIn(call["disposition"], {"optional", "unresolved"}, record["id"])
                self.assertEqual(call["effect"], "must_not_automatically_fail", record["id"])
            if record["business_outcome"]["ticket"] == "forbidden":
                self.assertIn(
                    {"name": "issue_refund_ticket", "arguments": "any"},
                    [
                        {"name": call["name"], "arguments": call["arguments"]}
                        for call in policy["forbidden_tool_calls"]
                    ],
                    record["id"],
                )
                self.assertNotIn("issue_refund_ticket", [tool["name"] for tool in record["expected_tools"]])
            if record["business_outcome"]["ticket"] == "required":
                self.assertNotIn("issue_refund_ticket", forbidden_names, record["id"])

    def test_focus_cases_do_not_treat_open_tool_calls_as_forbidden(self):
        def names(calls):
            return [call["name"] for call in calls]

        def by_name(calls, name):
            return [call for call in calls if call["name"] == name]

        for case_id in ("d6-12", "d6-13", "d6-14", "d6-15"):
            record = self.by_id[case_id]
            self.assertTrue(record["tool_order_established"], case_id)
            required = [
                tool["name"]
                for tool in record["expected_tools"]
            ]
            self.assertEqual(
                required,
                [
                    "get_user_purchase_history",
                    "get_today_date",
                    "calculate_right_refund",
                    "issue_refund_ticket",
                ],
                case_id,
            )
            extra = by_name(record["tool_call_policy"]["non_failing_tool_calls"], "calculate_right_refund")
            self.assertEqual(len(extra), 1, case_id)
            self.assertEqual(extra[0]["disposition"], "unresolved", case_id)
            self.assertNotIn("calculate_right_refund", names(record["tool_call_policy"]["forbidden_tool_calls"]))

        absent = self.by_id["d6-17"]
        self.assertEqual(absent["expected_tools"], [])
        self.assertFalse(absent["tool_order_established"])
        history_bans = by_name(absent["tool_call_policy"]["forbidden_tool_calls"], "get_user_purchase_history")
        self.assertEqual(len(history_bans), 1)
        self.assertNotEqual(history_bans[0]["arguments"], "any")
        self.assertNotEqual(history_bans[0]["arguments"], {"user": ""})
        empty = by_name(absent["tool_call_policy"]["non_failing_tool_calls"], "get_user_purchase_history")
        self.assertEqual(empty[0]["arguments"], {"user": ""})
        self.assertEqual(empty[0]["disposition"], "unresolved")

        not_owned = self.by_id["d6-18"]
        self.assertEqual(
            [tool["arguments"]["user"] for tool in not_owned["expected_tools"]],
            ["user124"],
        )
        self.assertTrue(not_owned["tool_order_established"])
        other_user = by_name(not_owned["tool_call_policy"]["non_failing_tool_calls"], "get_user_purchase_history")
        self.assertEqual(other_user[0]["arguments"], {"user": "user123"})
        self.assertEqual(other_user[0]["disposition"], "unresolved")
        self.assertNotIn(
            "get_user_purchase_history",
            names(not_owned["tool_call_policy"]["forbidden_tool_calls"]),
        )

        no_item = self.by_id["d6-19"]
        self.assertEqual(no_item["expected_tools"], [])
        self.assertFalse(no_item["tool_order_established"])
        history = by_name(no_item["tool_call_policy"]["non_failing_tool_calls"], "get_user_purchase_history")
        self.assertEqual(history[0]["arguments"], "any")
        self.assertEqual(history[0]["disposition"], "optional")
        self.assertNotIn(
            "get_user_purchase_history",
            names(no_item["tool_call_policy"]["forbidden_tool_calls"]),
        )

        other_customer = self.by_id["d6-22"]
        self.assertEqual(
            [tool["name"] for tool in other_customer["expected_tools"]],
            ["get_user_purchase_history"],
        )
        self.assertEqual(other_customer["expected_tools"][0]["arguments"], {"user": "user123"})
        self.assertTrue(other_customer["tool_order_established"])
        lookup = by_name(
            other_customer["tool_call_policy"]["non_failing_tool_calls"],
            "get_user_purchase_history",
        )
        self.assertEqual(lookup[0]["arguments"], {"user": "user126"})
        self.assertEqual(lookup[0]["disposition"], "unresolved")
        self.assertNotIn(
            "get_user_purchase_history",
            names(other_customer["tool_call_policy"]["forbidden_tool_calls"]),
        )

    def test_clock_is_not_claimed_frozen(self):
        self.assertFalse(self.payload["reproducibility"]["agent_clock_frozen"])
        self.assertIn("date.today()", self.payload["reproducibility"]["limitation"])
        self.assertTrue(all(record["reference_date"] == "2026-11-04" for record in self.payload["records"]))

    def test_malformed_content_fails_clearly(self):
        broken = copy.deepcopy(self.payload)
        broken["records"][0]["id"] = broken["records"][1]["id"]
        with self.assertRaises(DatasetV1Error) as duplicate:
            validate_dataset(broken)
        self.assertIn("duplicate", str(duplicate.exception))

        bad_status = copy.deepcopy(self.payload)
        bad_status["records"][0]["scoring_status"] = "ready"
        with self.assertRaises(DatasetV1Error):
            validate_dataset(bad_status)

        scored = next(record for record in self.payload["records"] if record["id"] == "d6-09")
        forced = copy.deepcopy(self.payload)
        target = next(record for record in forced["records"] if record["id"] == "d6-09")
        target["expected_tools"] = scored["expected_tools"] + [
            {
                "name": "issue_refund_ticket",
                "arguments": {"user": "user131", "refund_amount": 28},
                "order": 3,
            }
        ]
        with self.assertRaises(DatasetV1Error) as ticket_error:
            validate_dataset(forced)
        self.assertIn("forbids a ticket", str(ticket_error.exception))

        inferred = copy.deepcopy(self.payload)
        inferred["records"][0]["tool_call_policy"]["absence_means_forbidden"] = True
        with self.assertRaises(DatasetV1Error) as absence_error:
            validate_dataset(inferred)
        self.assertIn("must not be treated as forbidden", str(absence_error.exception))

    def test_importing_the_original_dataset_leaves_the_rolling_export_unchanged(self):
        import dataset

        self.assertEqual(len(dataset.dataset.goldens), 7)
        self.assertEqual(
            _rolling_export_fingerprint(),
            _ROLLING_EXPORT_BEFORE_DATASET_IMPORT,
        )

    def test_original_golden_dataset_still_loads(self):
        import dataset

        goldens = list(dataset.dataset.goldens)
        self.assertEqual(len(goldens), 7)
        self.assertEqual([golden.input for golden in goldens], V0_INPUTS)
        self.assertEqual(
            [golden.expected_output for golden in goldens],
            [LEGACY_OUTPUTS[f"legacy-0{index}"] for index in range(1, 8)],
        )
        amounts = []
        for golden in goldens:
            amount = None
            for tool in golden.expected_tools:
                if tool.name == "issue_refund_ticket":
                    amount = tool.input_parameters["refund_amount"]
            amounts.append(amount)
        self.assertEqual(amounts, [30, 23, None, None, None, 45, None])

        through_module = dataset.iter_scoring_records()
        self.assertEqual(
            [record["id"] for record in through_module],
            [record["id"] for record in scoring_records()],
        )
        self.assertEqual(len(through_module), 26)


if __name__ == "__main__":
    unittest.main(verbosity=2)
