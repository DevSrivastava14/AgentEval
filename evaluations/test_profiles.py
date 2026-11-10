"""Offline tests for dataset v1 evaluation profiles.

Run from the repository root:

    python evaluations/test_profiles.py

These tests do not call the refund agent, DeepEval evaluate(), or a model API.
"""

from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluations"))

from dataset_v1 import load_dataset_v1  # noqa: E402
from dataset_v1_plan import scoring_case_plans  # noqa: E402
from eval_persistence import EvaluationRun, commit_run, plan_cases  # noqa: E402
from profiles import (  # noqa: E402
    EXCLUDED_RECORD_IDS,
    FULL_RECORD_IDS,
    PROFILE_RECORD_IDS,
    QUICK_RECORD_IDS,
    STANDARD_RECORD_IDS,
    ProfileError,
    ensure_profile_dataset,
    select_profile,
)
from run_store import (  # noqa: E402
    SUMMARY_FIELDS,
    V1_DATASET_ID,
    V1_DATASET_VERSION,
    V1_REFERENCE_DATE,
    InvalidRunRecord,
    get_run,
    list_runs,
    validate_run,
)
import test_eval_persistence as fixtures  # noqa: E402


def _profile_recorder(name):
    plans = select_profile(name)
    goldens = [
        {
            "input": plan["input"],
            "expected_output": plan["expected_output"],
            "expected_tools": plan["expected_tools"],
        }
        for plan in plans
    ]
    base = fixtures._recorder([goldens[0]])
    return EvaluationRun(
        run_id=base.run_id,
        created_at=base.created_at,
        started_at=base.started_at,
        agent_clock_date=V1_REFERENCE_DATE,
        remaining_only=False,
        dataset_id=V1_DATASET_ID,
        dataset_version=V1_DATASET_VERSION,
        dataset_v1_used=True,
        dataset_reference_date=V1_REFERENCE_DATE,
        configuration=base.configuration,
        agent=base.agent,
        answer_formatter=base.answer_formatter,
        judge=base.judge,
        prompt_sha256=base.prompt_sha256,
        cases=plan_cases(goldens, [plan["record_id"] for plan in plans]),
        profile_name=name,
    ), plans


class ProfileSelectionTests(unittest.TestCase):
    def test_counts_ids_order_and_subsets(self):
        scored = [plan["record_id"] for plan in scoring_case_plans()]
        self.assertEqual(scored, list(FULL_RECORD_IDS))
        self.assertEqual(len(QUICK_RECORD_IDS), 6)
        self.assertEqual(len(STANDARD_RECORD_IDS), 18)
        self.assertEqual(len(FULL_RECORD_IDS), 26)
        self.assertEqual(
            [plan["record_id"] for plan in select_profile("quick")],
            list(QUICK_RECORD_IDS),
        )
        self.assertEqual(
            [plan["record_id"] for plan in select_profile("standard")],
            list(STANDARD_RECORD_IDS),
        )
        self.assertEqual(
            [plan["record_id"] for plan in select_profile("full")],
            scored,
        )
        self.assertTrue(set(QUICK_RECORD_IDS) <= set(STANDARD_RECORD_IDS) <= set(FULL_RECORD_IDS))
        self.assertEqual(
            [record_id for record_id in FULL_RECORD_IDS if record_id in set(STANDARD_RECORD_IDS)],
            list(STANDARD_RECORD_IDS),
        )
        self.assertEqual(
            [record_id for record_id in STANDARD_RECORD_IDS if record_id in set(QUICK_RECORD_IDS)],
            list(QUICK_RECORD_IDS),
        )
        for record_id in EXCLUDED_RECORD_IDS:
            self.assertNotIn(record_id, FULL_RECORD_IDS)

    def test_selected_plans_keep_the_same_sequence_for_execution_and_storage(self):
        plans = select_profile("quick")
        record_ids = [plan["record_id"] for plan in plans]
        cases = plan_cases(
            [
                {
                    "input": plan["input"],
                    "expected_output": plan["expected_output"],
                    "expected_tools": plan["expected_tools"],
                }
                for plan in plans
            ],
            record_ids,
        )
        self.assertEqual([case["record_id"] for case in cases], record_ids)
        self.assertEqual([case["input"] for case in cases], [plan["input"] for plan in plans])
        self.assertEqual([case["ordinal"] for case in cases], list(range(6)))

    def test_unknown_profile_and_profile_without_dataset_v1_are_rejected(self):
        with self.assertRaises(ProfileError):
            select_profile("nightly")
        with self.assertRaises(ProfileError) as caught:
            ensure_profile_dataset("quick", False)
        self.assertIn("--dataset-v1", str(caught.exception))
        ensure_profile_dataset(None, False)
        ensure_profile_dataset("full", True)
        self.assertEqual(set(PROFILE_RECORD_IDS), {"quick", "standard", "full"})

    def test_selection_does_not_mutate_the_source_dataset_or_plans(self):
        before_dataset = copy.deepcopy(load_dataset_v1())
        before_plans = copy.deepcopy(scoring_case_plans())
        selected = {name: select_profile(name) for name in ("quick", "standard", "full")}
        selected["quick"][0]["input"] = "mutated by the caller"
        self.assertEqual(load_dataset_v1(), before_dataset)
        self.assertEqual(scoring_case_plans(), before_plans)
        self.assertEqual(
            [plan["record_id"] for plan in selected["standard"]],
            list(STANDARD_RECORD_IDS),
        )


class ProfilePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_quick_run_stores_six_cases_and_keeps_the_dataset_count(self):
        recorder, plans = _profile_recorder("quick")
        for ordinal in range(6):
            fixtures._seal(recorder, ordinal, answer=f"answer {ordinal}")
        recorder.capture_stage1(
            fixtures._export(
                [plan["input"] for plan in plans],
                fixtures.STARTED,
                fixtures.STARTED,
            ),
            fixtures.CAPTURED,
        )
        fixtures._stage2(recorder, fixtures.FULL_METRICS, 0.5)
        commit_run(recorder.finish(**fixtures._timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "completed")
        self.assertEqual(loaded["dataset"]["id"], V1_DATASET_ID)
        self.assertEqual(loaded["dataset"]["version"], V1_DATASET_VERSION)
        self.assertEqual(loaded["dataset"]["reference_date"], V1_REFERENCE_DATE)
        self.assertEqual(loaded["dataset"]["case_count"], 26)
        self.assertEqual(len(loaded["cases"]), 6)
        self.assertEqual(
            [case["record_id"] for case in loaded["cases"]],
            list(QUICK_RECORD_IDS),
        )
        self.assertEqual(loaded["profile"]["name"], "quick")
        self.assertEqual(loaded["profile"]["expected_count"], 6)
        self.assertEqual(loaded["profile"]["completed_count"], 6)
        self.assertEqual(loaded["profile"]["selected_record_ids"], list(QUICK_RECORD_IDS))
        self.assertEqual(loaded["stage1"]["status"], "attached")
        self.assertEqual(loaded["stage1"]["attached_ordinals"], list(range(6)))
        self.assertEqual(loaded["cases"][0]["stage1_metrics"][0]["score"], 0.25)
        summary = list_runs(self.root)[0]
        self.assertEqual(set(summary), set(SUMMARY_FIELDS))
        self.assertNotIn("profile", summary)
        self.assertEqual(summary["case_count"], 26)
        self.assertEqual(summary["sealed_cases"], 6)

    def test_plain_dataset_v1_record_omits_profile(self):
        plans = scoring_case_plans()
        recorder, _ = _profile_recorder("full")
        recorder.profile_name = None
        self.assertEqual(len(recorder.cases), 26)
        self.assertEqual(
            [case["record_id"] for case in recorder.cases],
            [plan["record_id"] for plan in plans],
        )
        recorder.fail_agent(0, RuntimeError("stop"))
        recorder.capture_stage1(None, None)
        run = recorder.finish(**fixtures._timing(None))
        self.assertNotIn("profile", run)
        self.assertEqual(run["dataset"]["case_count"], 26)
        self.assertEqual(len(run["cases"]), 26)
        validate_run(run)

    def test_full_profile_records_all_26_cases(self):
        recorder, plans = _profile_recorder("full")
        for ordinal in range(26):
            fixtures._seal(recorder, ordinal)
        recorder.capture_stage1(
            fixtures._export(
                [plan["input"] for plan in plans],
                fixtures.STARTED,
                fixtures.STARTED,
            ),
            fixtures.CAPTURED,
        )
        fixtures._stage2(recorder, fixtures.FULL_METRICS, 0.4)
        run = recorder.finish(**fixtures._timing())
        self.assertEqual(run["profile"]["name"], "full")
        self.assertEqual(run["profile"]["expected_count"], 26)
        self.assertEqual(run["profile"]["completed_count"], 26)
        self.assertEqual(run["dataset"]["case_count"], 26)
        self.assertEqual(len(run["cases"]), 26)
        validate_run(run)

    def test_standard_run_stores_the_eighteen_selected_cases(self):
        recorder, _ = _profile_recorder("standard")
        for ordinal in range(18):
            fixtures._seal(recorder, ordinal)
        stale = fixtures._export(
            [case["input"] for case in recorder.cases],
            fixtures.STARTED,
            fixtures.STARTED,
        )
        recorder.capture_stage1(stale, fixtures.CAPTURED, export_finalized=False)
        fixtures._stage2(recorder, fixtures.FULL_METRICS, 0.5)
        commit_run(recorder.finish(**fixtures._timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)
        self.assertEqual(loaded["status"], "completed")
        self.assertEqual(loaded["dataset"]["case_count"], 26)
        self.assertEqual(len(loaded["cases"]), 18)
        self.assertEqual(
            [case["record_id"] for case in loaded["cases"]],
            list(STANDARD_RECORD_IDS),
        )
        self.assertEqual(loaded["profile"]["name"], "standard")
        self.assertEqual(loaded["profile"]["selected_record_ids"], list(STANDARD_RECORD_IDS))
        self.assertEqual(loaded["profile"]["expected_count"], 18)
        self.assertEqual(loaded["profile"]["completed_count"], 18)
        validate_run(loaded)

    def test_quick_first_case_agent_failure_saves_zero_completed(self):
        recorder, _ = _profile_recorder("quick")
        recorder.fail_agent(0, RuntimeError("stop"))
        recorder.capture_stage1(None, None)
        commit_run(recorder.finish(**fixtures._timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)
        self.assertEqual(loaded["status"], "failed")
        self.assertEqual(loaded["failure"]["phase"], "agent")
        self.assertEqual(loaded["failure"]["case_ordinal"], 0)
        self.assertEqual(loaded["profile"]["expected_count"], 6)
        self.assertEqual(loaded["profile"]["completed_count"], 0)
        self.assertEqual(loaded["cases"][0]["case_status"], "agent_failed")
        for case in loaded["cases"][1:]:
            self.assertEqual(case["case_status"], "not_run")
        self.assertEqual(loaded["dataset"]["case_count"], 26)
        self.assertEqual(len(loaded["cases"]), 6)

    def test_partial_profile_counts_only_completed_cases(self):
        recorder, _ = _profile_recorder("quick")
        fixtures._seal(recorder, 0, answer="kept")
        recorder.fail_agent(1, RuntimeError("stop"))
        stale = fixtures._export([recorder.cases[0]["input"]], fixtures.STARTED, fixtures.STARTED)
        recorder.capture_stage1(stale, fixtures.CAPTURED, export_finalized=False)
        run = recorder.finish(**fixtures._timing(None))
        self.assertEqual(run["status"], "partial")
        self.assertEqual(run["profile"]["expected_count"], 6)
        self.assertEqual(run["profile"]["completed_count"], 0)
        self.assertEqual(run["cases"][0]["case_status"], "agent_completed")
        validate_run(run)

    def test_old_run_without_profile_remains_valid(self):
        recorder = fixtures._recorder(fixtures._goldens())
        for ordinal in range(7):
            fixtures._seal(recorder, ordinal)
        recorder.capture_stage1(
            fixtures._export(
                [f"refund case {ordinal}" for ordinal in range(7)],
                fixtures.STARTED,
                fixtures.STARTED,
            ),
            fixtures.CAPTURED,
        )
        fixtures._stage2(recorder, fixtures.FULL_METRICS, 0.5)
        run = recorder.finish(**fixtures._timing())
        self.assertNotIn("profile", run)
        validate_run(run)
        commit_run(run, self.root)
        self.assertNotIn("profile", get_run(run["run_id"], self.root))

    def test_invalid_profile_records_are_rejected(self):
        recorder, _ = _profile_recorder("quick")
        for ordinal in range(6):
            fixtures._seal(recorder, ordinal)
        stale = fixtures._export(
            [case["input"] for case in recorder.cases],
            fixtures.STARTED,
            fixtures.STARTED,
        )
        recorder.capture_stage1(stale, fixtures.CAPTURED, export_finalized=False)
        fixtures._stage2(recorder, fixtures.FULL_METRICS, 0.5)
        run = recorder.finish(**fixtures._timing())

        wrong_count = dict(run)
        wrong_count["profile"] = dict(run["profile"], completed_count=5)
        with self.assertRaises(InvalidRunRecord):
            validate_run(wrong_count)

        wrong_ids = dict(run)
        wrong_ids["profile"] = dict(run["profile"], selected_record_ids=list(reversed(QUICK_RECORD_IDS)))
        with self.assertRaises(InvalidRunRecord):
            validate_run(wrong_ids)

        unknown = dict(run)
        unknown["profile"] = dict(run["profile"], name="nightly")
        with self.assertRaises(InvalidRunRecord):
            validate_run(unknown)

        original = fixtures._recorder(fixtures._goldens())
        original.fail_agent(0, RuntimeError("stop"))
        original.capture_stage1(None, None)
        seven = original.finish(**fixtures._timing(None))
        seven["profile"] = run["profile"]
        with self.assertRaises(InvalidRunRecord):
            validate_run(seven)

        extra = dict(run)
        extra["profile"] = dict(run["profile"], note="extra")
        with self.assertRaises(InvalidRunRecord):
            validate_run(extra)

        mismatched = dict(run)
        mismatched["cases"] = [dict(case) for case in run["cases"]]
        mismatched["cases"][0]["record_id"] = run["cases"][1]["record_id"]
        mismatched["cases"][1]["record_id"] = run["cases"][0]["record_id"]
        self.assertEqual(
            mismatched["profile"]["selected_record_ids"],
            list(QUICK_RECORD_IDS),
        )
        with self.assertRaises(InvalidRunRecord) as caught:
            validate_run(mismatched)
        self.assertIn("stored record ids do not match the profile", str(caught.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
