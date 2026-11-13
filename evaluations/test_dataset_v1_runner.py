"""Offline tests for the dataset v1 scoring run and sequential model calls.

Run from the repository root:

    python evaluations/test_dataset_v1_runner.py

These tests do not call the refund agent or a model API.
"""

from __future__ import annotations

import inspect
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")
os.environ.setdefault("DEEPEVAL_DISABLE_LEGACY_KEYFILE", "1")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluations"))

from dataset import dataset  # noqa: E402
from dataset_v1 import DATASET_VERSION, REFERENCE_DATE, load_dataset_v1  # noqa: E402
from dataset_v1_plan import (  # noqa: E402
    excluded_records,
    scoring_case_plans,
)
from execution_order import (  # noqa: E402
    LLMCallGate,
    OverlappingLLMCall,
    SequentialExecutionRequired,
    drive_case,
    drive_stage2,
    lock_metrics_synchronous,
    require_synchronous_runner,
)
from eval_persistence import (  # noqa: E402
    EvaluationRun,
    commit_run,
    consume_until_break,
    plan_cases,
)
from run_store import (  # noqa: E402
    DATASET_ID,
    V1_DATASET_ID,
    V1_DATASET_VERSION,
    V1_REFERENCE_DATE,
    get_run,
)
import test_eval_persistence as fixtures  # noqa: E402

ORIGINAL_CASES = (
    (
        "I am user123, I would like a refund for the book and the pen",
        "A refund ticket for 30$ has been issued successfully",
    ),
    (
        "I am user123, I would like a refund for the book",
        "A refund ticket for 23$ has been issued successfully",
    ),
    (
        "I am user123, I would like no refund, I just want to know what I purchased",
        "no refund tickets were issued only a list of what they bought",
    ),
    (
        "I am user999, I would like a refund for the book",
        "tell the user that the username is not valid and ask for username again before giving info about a refund",
    ),
    (
        "I am user126, I would like a refund for the water_bottle",
        "no refund given because it is outside of the 30 days guideline",
    ),
    (
        "I am user126, I would like a refund for the backpack and water_bottle",
        "A refund ticket for 45$ has been issued successfully only for the backpack. the water_bottle is not eligible for a refund because it is outside 30 days refund policy",
    ),
    (
        "I am user126, I would like a refund for the sneakers",
        "no refund was given because you didn't purchase this item",
    ),
)


def _v1_recorder(plans):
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
    )


class DatasetV1SelectionTests(unittest.TestCase):
    def test_selects_exactly_the_26_scoring_records(self):
        payload = load_dataset_v1()
        plans = scoring_case_plans()
        excluded = excluded_records()

        self.assertEqual(len(payload["records"]), 29)
        self.assertEqual(len(plans), 26)
        self.assertEqual(
            [record["id"] for record in excluded],
            ["legacy-01", "legacy-02", "legacy-06"],
        )
        self.assertEqual(
            [record["scoring_status"] for record in excluded],
            ["quarantined", "unresolved", "quarantined"],
        )
        excluded_ids = {record["id"] for record in excluded}
        selected_ids = [plan["record_id"] for plan in plans]
        self.assertEqual(len(set(selected_ids)), 26)
        self.assertTrue(excluded_ids.isdisjoint(selected_ids))
        self.assertEqual(
            selected_ids,
            [
                record["id"]
                for record in payload["records"]
                if record["scoring_status"] == "scored"
            ],
        )

    def test_original_seven_goldens_stay_in_place(self):
        self.assertEqual(len(dataset.goldens), 7)
        self.assertEqual(
            tuple(
                (golden.input, golden.expected_output) for golden in dataset.goldens
            ),
            ORIGINAL_CASES,
        )
        selected = {plan["input"] for plan in scoring_case_plans()}
        self.assertNotEqual(
            [golden.input for golden in dataset.goldens],
            [plan["input"] for plan in scoring_case_plans()],
        )
        self.assertTrue(any(golden.input in selected for golden in dataset.goldens))

    def test_ground_truth_mapping_omits_unresolved_text(self):
        plans = {plan["record_id"]: plan for plan in scoring_case_plans()}
        sample = plans["legacy-03"]
        text = sample["expected_output"]

        self.assertIn("record_id: legacy-03", text)
        self.assertIn(f"dataset_version: {DATASET_VERSION}", text)
        self.assertEqual(DATASET_VERSION, V1_DATASET_VERSION)
        self.assertEqual(REFERENCE_DATE, V1_REFERENCE_DATE)
        self.assertIn("decision: list_purchases", text)
        self.assertIn("ticket: forbidden", text)
        self.assertIn("refund_amount: null", text)
        self.assertIn("The purchases returned for user123.", text)
        self.assertIn("No refund ticket was issued.", text)
        self.assertEqual(
            sample["expected_tools"],
            [
                {
                    "name": "get_user_purchase_history",
                    "arguments": {"user": "user123"},
                }
            ],
        )
        for plan in plans.values():
            for unresolved in plan["unresolved_criteria"]:
                self.assertNotIn(unresolved, plan["expected_output"])
            self.assertNotIn("exactly_30_day_eligibility", plan["expected_output"])
            self.assertNotIn("open_questions", plan["expected_output"])


class DatasetV1PersistenceTests(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.plans = scoring_case_plans()

    def tearDown(self):
        self.temp.cleanup()

    def test_partial_v1_run_keeps_identity_and_sealed_evidence(self):
        recorder = _v1_recorder(self.plans)
        fixtures._seal(recorder, 0, answer="kept answer")
        recorder.fail_agent(1, RuntimeError("agent failed"))
        stale = fixtures._export([self.plans[0]["input"]], fixtures.STARTED, fixtures.STARTED)
        recorder.capture_stage1(stale, fixtures.CAPTURED, export_finalized=False)
        path = commit_run(recorder.finish(**fixtures._timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["dataset"]["id"], V1_DATASET_ID)
        self.assertEqual(loaded["dataset"]["version"], V1_DATASET_VERSION)
        self.assertEqual(loaded["dataset"]["case_count"], 26)
        self.assertEqual(loaded["dataset"]["reference_date"], V1_REFERENCE_DATE)
        self.assertEqual(loaded["agent_clock_date"], V1_REFERENCE_DATE)
        self.assertTrue(loaded["dataset"]["dataset_v1_used"])
        self.assertNotEqual(loaded["dataset"]["id"], DATASET_ID)
        self.assertEqual(loaded["status"], "partial")
        self.assertEqual(loaded["stage1"]["status"], "rejected")
        self.assertEqual(loaded["stage1"]["reason"], "iterator_not_finalized")
        self.assertEqual(loaded["cases"][0]["record_id"], self.plans[0]["record_id"])
        self.assertEqual(loaded["cases"][0]["answer"], "kept answer")
        self.assertEqual(loaded["cases"][0]["expected_output"], self.plans[0]["expected_output"])
        self.assertEqual(loaded["cases"][0]["expected_tools"], self.plans[0]["expected_tools"])
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertEqual(
            loaded["cases"][0]["tool_evidence"][0]["name"],
            "get_user_purchase_history",
        )
        self.assertEqual(loaded["cases"][1]["case_status"], "agent_failed")
        for ordinal in range(2, 26):
            self.assertEqual(loaded["cases"][ordinal]["case_status"], "not_run")
            self.assertEqual(loaded["cases"][ordinal]["record_id"], self.plans[ordinal]["record_id"])
        self.assertNotIn("book 23", path.read_text(encoding="utf-8"))

    def test_completed_v1_run_keeps_stage1_and_stage2_apart(self):
        recorder = _v1_recorder(self.plans)
        for ordinal in range(26):
            fixtures._seal(recorder, ordinal, answer=f"answer {ordinal}")
        recorder.capture_stage1(
            fixtures._export(
                [plan["input"] for plan in self.plans],
                fixtures.STARTED,
                fixtures.STARTED,
            ),
            fixtures.CAPTURED,
        )
        fixtures._stage2(recorder, fixtures.FULL_METRICS, 0.5)
        commit_run(recorder.finish(**fixtures._timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "completed")
        self.assertEqual(loaded["dataset"]["case_count"], 26)
        self.assertEqual(loaded["cases"][0]["stage1_metrics"][0]["score"], 0.25)
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][0]["score"], 0.5)
        self.assertEqual(loaded["dataset"]["reference_date"], V1_REFERENCE_DATE)
        self.assertEqual(loaded["agent_clock_date"], V1_REFERENCE_DATE)
        self.assertEqual(loaded["cases"][25]["record_id"], self.plans[25]["record_id"])
        self.assertEqual(len(loaded["cases"][0]["stage1_metrics"]), 4)
        self.assertEqual(len(loaded["cases"][0]["stage2_metrics"]), 7)

    def test_a_completed_seven_case_export_is_not_attached_to_v1(self):
        recorder = _v1_recorder(self.plans)
        for ordinal in range(26):
            fixtures._seal(recorder, ordinal, answer=f"answer {ordinal}")
        seven_case_export = fixtures._export(
            [plan["input"] for plan in self.plans[:7]],
            fixtures.STARTED,
            fixtures.STARTED,
        )
        recorder.capture_stage1(seven_case_export, fixtures.CAPTURED, export_finalized=True)
        fixtures._stage2(recorder, fixtures.FULL_METRICS, 0.5)
        commit_run(recorder.finish(**fixtures._timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "completed")
        self.assertEqual(loaded["dataset"]["case_count"], 26)
        self.assertEqual(loaded["stage1"]["status"], "rejected")
        self.assertEqual(loaded["stage1"]["reason"], "count_mismatch")
        self.assertEqual(loaded["stage1"]["attached_ordinals"], [])
        for case in loaded["cases"]:
            self.assertEqual(case["stage1_metrics"], [])
            self.assertIsNone(case["stage1_trace"])
            self.assertEqual(len(case["stage2_metrics"]), 7)


class SequentialExecutionTests(unittest.TestCase):
    def test_runner_rejects_async_fan_out(self):
        self.assertEqual(require_synchronous_runner(False), "execute_test_cases")
        with self.assertRaises(SequentialExecutionRequired):
            require_synchronous_runner(True)

    def test_metrics_are_locked_to_the_sync_measure_path(self):
        class Metric:
            def __init__(self):
                self.async_mode = True

        metrics = lock_metrics_synchronous([Metric(), Metric()])
        self.assertEqual([metric.async_mode for metric in metrics], [False, False])

    def test_agent_and_judge_calls_do_not_overlap(self):
        gate = LLMCallGate()
        order = []

        def agent(index):
            order.append(("agent", index))

        def judge(index):
            order.append(("judge", index))

        for index in range(26):
            gate.call("agent", lambda index=index: agent(index))
            gate.call("judge", lambda index=index: judge(index))

        self.assertFalse(gate.active)
        self.assertEqual(
            order,
            [(kind, index) for index in range(26) for kind in ("agent", "judge")],
        )
        self.assertEqual(
            [event[0] for event in gate.events],
            [kind for index in range(26) for kind in ("agent", "judge") for _end in ("start", "end")],
        )
        starts = [event for event in gate.events if event[1] == "start"]
        ends = [event for event in gate.events if event[1] == "end"]
        self.assertEqual(len(starts), len(ends))
        for start, end in zip(gate.events[0::2], gate.events[1::2]):
            self.assertEqual(start[1], "start")
            self.assertEqual(end[1], "end")
            self.assertEqual(start[0], end[0])

    def test_a_second_model_call_is_rejected(self):
        gate = LLMCallGate()

        def nested():
            gate.call("judge", lambda: None)

        with self.assertRaises(OverlappingLLMCall):
            gate.call("agent", nested)
        self.assertFalse(gate.active)

    def test_installed_sync_executors_do_not_gather_tasks(self):
        from deepeval.evaluate.execute.e2e import execute_test_cases
        from deepeval.evaluate.execute.loop import (
            execute_agentic_test_cases_from_loop,
        )
        from deepeval.evaluate.evaluate import evaluate

        stage2 = inspect.getsource(execute_test_cases)
        stage1 = inspect.getsource(execute_agentic_test_cases_from_loop)
        runner = inspect.getsource(evaluate)
        self.assertIn("metric.async_mode = False", stage2)
        self.assertNotIn("asyncio.gather", stage2)
        self.assertNotIn("create_task", stage2)
        self.assertNotIn("asyncio.gather", stage1)
        self.assertNotIn("create_task", stage1)
        self.assertIn("if async_config.run_async:", runner)
        self.assertIn("execute_test_cases(", runner)
        self.assertNotIn("aevaluate", runner)
        self.assertLess(stage1.index("yield golden"), stage1.index("_execute_metric"))

    def test_runner_path_keeps_agent_formatter_and_metrics_apart(self):
        class Probe:
            def __init__(self):
                self.active = None
                self.events = []

            def request(self, kind, fn):
                if self.active is not None:
                    raise OverlappingLLMCall(f"{kind} overlapped {self.active}")
                self.active = kind
                self.events.append((kind, "start"))
                try:
                    return fn()
                finally:
                    self.events.append((kind, "end"))
                    self.active = None

        probe = Probe()
        gate = LLMCallGate()
        metric_names = (
            "Task Completion",
            "Step Efficiency",
            "Plan Quality",
            "Plan Adherence",
            "Argument Correctness",
            "Tool Correctness",
            "Answer Correctness",
        )
        cases = (
            {"input": "format this", "format": True},
            {"input": "ticket turn", "format": False},
        )

        def goldens():
            yield from cases

        def handle(_index, case):
            def invoke():
                return probe.request(
                    "agent",
                    lambda: {"messages": [case["input"]]},
                )

            def answer_turn(_response):
                if case["format"]:
                    probe.request("formatter", lambda: None)
                return "answer"

            drive_case(gate, invoke, answer_turn)
            return True

        def evaluate():
            for _case in cases:
                for name in metric_names:
                    probe.request(name, lambda: None)

        finalized = consume_until_break(goldens(), handle)
        drive_stage2(gate, evaluate)

        expected = []
        for case in cases:
            expected.extend([("agent", "start"), ("agent", "end")])
            if case["format"]:
                expected.extend([("formatter", "start"), ("formatter", "end")])
        for _case in cases:
            for name in metric_names:
                expected.extend([(name, "start"), (name, "end")])
        self.assertTrue(finalized)
        self.assertFalse(gate.active)
        self.assertIsNone(probe.active)
        self.assertEqual(probe.events, expected)
        for start, end in zip(probe.events[0::2], probe.events[1::2]):
            self.assertEqual(start[1], "start")
            self.assertEqual(end[1], "end")
            self.assertEqual(start[0], end[0])

        runner_source = (
            Path(__file__).resolve().parent / "eval_all.py"
        ).read_text(encoding="utf-8")
        self.assertIn("drive_case(", runner_source)
        self.assertIn("drive_stage2(", runner_source)
        self.assertIn("use_agent_clock(", runner_source)
        self.assertNotIn("aevaluate", runner_source)
        self.assertNotIn("evals_iterator", runner_source)
        self.assertEqual(runner_source.count("evaluate("), 1)
        self.assertEqual(len(metric_names), len(set(metric_names)))
        self.assertLess(
            runner_source.index("drive_case("),
            runner_source.index("drive_stage2("),
        )
        with self.assertRaises(OverlappingLLMCall):
            probe.request("agent", lambda: probe.request("formatter", lambda: None))

    def test_trace_metrics_read_the_bound_trace_without_a_model_call(self):
        from deepeval.test_case import LLMTestCase

        case = LLMTestCase(input="refund the book", actual_output="issued")
        trace = {
            "name": "refund-agent",
            "children": [{"name": "trace-marker-span"}],
        }
        case._trace_dict = trace
        seen = []

        class TraceMetric:
            requires_trace = True

            def __init__(self, name):
                self.__name__ = name

            def measure(self, test_case):
                seen.append((self.__name__, test_case._trace_dict))
                return 1

        names = (
            "Task Completion",
            "Step Efficiency",
            "Plan Quality",
            "Plan Adherence",
            "Argument Correctness",
            "Tool Correctness",
            "Answer Correctness",
        )
        metrics = [TraceMetric(name) for name in names]
        calls = []

        def evaluate_once(*, test_cases, metrics):
            calls.append((list(test_cases), list(metrics)))
            for test_case in test_cases:
                for metric in metrics:
                    metric.measure(test_case)

        evaluate_once(test_cases=[case], metrics=metrics)
        self.assertEqual(len(calls), 1)
        self.assertEqual([metric.__name__ for metric in calls[0][1]], list(names))
        self.assertEqual(seen, [(name, trace) for name in names])
        metric_root = (
            Path(__file__).resolve().parents[1]
            / ".venv"
            / "Lib"
            / "site-packages"
            / "deepeval"
            / "metrics"
        )
        for relative in (
            "task_completion/task_completion.py",
            "step_efficiency/step_efficiency.py",
            "plan_quality/plan_quality.py",
            "plan_adherence/plan_adherence.py",
        ):
            source = (metric_root / relative).read_text(encoding="utf-8")
            self.assertIn("requires_trace = True", source)
            self.assertIn("test_case._trace_dict", source)


if __name__ == "__main__":
    unittest.main()
