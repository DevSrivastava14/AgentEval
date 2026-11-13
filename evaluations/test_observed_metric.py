"""Offline tests for the Stage 2 metric wrapper.

Run from the repository root:

    python evaluations/test_observed_metric.py

The metrics are fakes. DeepEval's sync executor runs them. No model client
is constructed and no provider is called.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluations"))

from deepeval.evaluate.configs import CacheConfig, DisplayConfig, ErrorConfig
from deepeval.evaluate.execute.e2e import execute_test_cases
from deepeval.metrics.base_metric import BaseMetric
from deepeval.metrics.utils import check_at_least_one_metric_has_threshold
from deepeval.test_case import LLMTestCase

from eval_persistence import commit_run
from run_store import get_run
from observed_metric import _ObservedMetric, _stage2_progress
from schema_response import SchemaResponseError
from test_eval_persistence import (  # noqa: E402
    CAPTURED,
    STARTED,
    _export,
    _goldens,
    _recorder,
    _seal,
    _timing,
)


class FakeMetric(BaseMetric):
    def __init__(self, name, threshold, score, *, fail_on_call=None, stale_score=None):
        self.name = name
        self.threshold = threshold
        self._score_to_set = score
        self._fail_on_call = fail_on_call
        self._stale_score = stale_score
        self.calls = 0
        self.score = None
        self.success = None
        self.error = None
        self.reason = None
        self.evaluation_model = "fake-judge"
        self.async_mode = False

    @property
    def __name__(self):
        return self.name

    def measure(self, test_case, *args, **kwargs):
        self.calls += 1
        if self._fail_on_call == self.calls:
            self.score = self._stale_score
            self.success = True
            self.reason = "should not be stored"
            raise RuntimeError("RateLimitError: too many requests")
        self.score = self._score_to_set
        self.success = True
        self.reason = "measured"
        self.evaluation_model = "fake-judge"
        return self.score

    async def a_measure(self, test_case, *args, **kwargs):
        raise AssertionError("async measure was called")


def _execute(cases, metrics):
    return execute_test_cases(
        cases,
        metrics,
        error_config=ErrorConfig(ignore_errors=False, skip_on_missing_params=False),
        display_config=DisplayConfig(show_indicator=False, print_results=False),
        cache_config=CacheConfig(write_cache=False, use_cache=False),
        _use_bar_indicator=False,
    )


class ObservedMetricTests(unittest.TestCase):
    def test_wrapper_reads_the_inner_metric_before_and_after_measure(self):
        inner = FakeMetric("Task Completion", 0.8, 0.91)
        wrapped = _ObservedMetric(inner)

        self.assertEqual(wrapped.threshold, 0.8)
        self.assertEqual(wrapped.__name__, "Task Completion")
        self.assertIsNone(wrapped.score)
        self.assertIsNone(wrapped.success)
        check_at_least_one_metric_has_threshold([wrapped])

        wrapped.measure(LLMTestCase(input="refund", actual_output="kept"))

        self.assertEqual(wrapped.score, 0.91)
        self.assertIs(wrapped.success, True)
        self.assertEqual(wrapped.reason, "measured")
        self.assertEqual(wrapped.evaluation_model, "fake-judge")
        self.assertIsNone(wrapped.error)
        self.assertIs(wrapped.is_successful(), True)
        self.assertIs(inner.success, True)
        self.assertEqual(wrapped.snapshots[0]["score"], 0.91)
        self.assertEqual(wrapped.snapshots[0]["name"], "Task Completion")
        self.assertIs(wrapped.snapshots[0]["success"], True)

    def test_is_successful_uses_the_real_threshold(self):
        inner = FakeMetric("Step Efficiency", 0.8, 0.2)
        wrapped = _ObservedMetric(inner)
        wrapped.measure(LLMTestCase(input="refund", actual_output="kept"))
        inner.success = True

        self.assertIs(wrapped.is_successful(), False)
        self.assertIs(inner.success, False)
        self.assertIsNotNone(inner.success)

    def test_execute_test_cases_measures_and_snapshots_the_verdict(self):
        inner = FakeMetric("Task Completion", 0.8, 0.91)
        wrapped = _ObservedMetric(inner)
        check_at_least_one_metric_has_threshold([wrapped])

        results = _execute(
            [LLMTestCase(input="refund case 0", actual_output="answer 0")],
            [wrapped],
        )

        self.assertEqual(inner.calls, 1)
        self.assertEqual(len(wrapped.snapshots), 1)
        self.assertEqual(wrapped.snapshots[0]["name"], "Task Completion")
        self.assertEqual(wrapped.snapshots[0]["score"], 0.91)
        self.assertIs(wrapped.snapshots[0]["success"], True)
        verdict = results[0].metrics_data[0]
        self.assertEqual(verdict.name, "Task Completion")
        self.assertEqual(verdict.threshold, 0.8)
        self.assertEqual(verdict.score, 0.91)
        self.assertIs(verdict.success, True)
        self.assertIsNone(verdict.error)
        self.assertIs(inner.success, True)

    def test_mutated_then_raised_metric_persists_without_a_score(self):
        names = ["Task Completion", "Step Efficiency"]
        recorder = _recorder(_goldens(), names=names)
        _seal(recorder, 0, answer="answer 0")
        _seal(recorder, 1, answer="answer 1")
        recorder.capture_stage1(
            _export(["refund case 0", "refund case 1"], STARTED, STARTED),
            CAPTURED,
            export_finalized=False,
        )
        first = FakeMetric("Task Completion", 0.8, 0.91)
        second = FakeMetric(
            "Step Efficiency",
            0.8,
            0.4,
            fail_on_call=2,
            stale_score=0.77,
        )
        observed = [_ObservedMetric(first), _ObservedMetric(second)]
        check_at_least_one_metric_has_threshold(observed)
        cases = [
            LLMTestCase(input="refund case 0", actual_output="answer 0"),
            LLMTestCase(input="refund case 1", actual_output="answer 1"),
        ]

        with self.assertRaises(RuntimeError) as caught:
            _execute(cases, observed)

        self.assertEqual(first.calls, 2)
        self.assertEqual(second.calls, 2)
        # The failed measure wrote a score before raising. DeepEval's case
        # finalizer may recompute success from that score. The saved verdict
        # must not keep either value.
        self.assertEqual(second.score, 0.77)
        self.assertEqual(len(observed[0].snapshots), 2)
        self.assertEqual(len(observed[1].snapshots), 1)
        self.assertEqual(observed[1].snapshots[0]["score"], 0.4)
        rows = _stage2_progress(observed, 2)
        recorder.record_stage2_progress(rows, caught.exception)

        with tempfile.TemporaryDirectory() as directory:
            commit_run(recorder.finish(**_timing()), directory)
            loaded = get_run(recorder.run_id, directory)

        self.assertEqual(loaded["status"], "partial")
        self.assertNotEqual(loaded["status"], "completed")
        self.assertEqual(loaded["failure"]["phase"], "judge")
        self.assertEqual(loaded["cases"][0]["case_status"], "completed")
        self.assertEqual(loaded["cases"][0]["answer"], "answer 0")
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][0]["score"], 0.91)
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][1]["score"], 0.4)
        self.assertEqual(loaded["cases"][1]["case_status"], "judge_failed")
        self.assertEqual(loaded["cases"][1]["answer"], "answer 1")
        self.assertEqual(loaded["cases"][1]["stage2_metrics"][0]["score"], 0.91)
        failed = loaded["cases"][1]["stage2_metrics"][1]
        self.assertEqual(failed["name"], "Step Efficiency")
        self.assertIsNone(failed["score"])
        self.assertIsNone(failed["success"])
        self.assertEqual(failed["error"], "RateLimitError: too many requests")
        self.assertEqual(loaded["cases"][1]["stage1_metrics"], [])
        self.assertEqual(
            loaded["cases"][0]["tool_evidence"][0]["name"],
            "get_user_purchase_history",
        )

    def test_schema_failure_keeps_earlier_scores_and_continues(self):
        class Broken(FakeMetric):
            def measure(self, test_case, *args, **kwargs):
                self.calls += 1
                self.score = 0.77
                self.success = True
                self.reason = "stale"
                if self.calls == 1:
                    raise SchemaResponseError("Nemotron returned invalid JSON for PlanAdherenceScore")
                self.score = self._score_to_set
                self.success = True
                self.reason = "measured"
                self.error = None
                return self.score

        first = FakeMetric("Task Completion", 0.8, 0.91)
        broken = Broken("Plan Adherence", 0.8, 0.4)
        later = FakeMetric("Argument Correctness", 0.8, 0.2)
        observed = [_ObservedMetric(metric) for metric in (first, broken, later)]
        check_at_least_one_metric_has_threshold(observed)
        cases = [
            LLMTestCase(input="refund case 0", actual_output="answer 0"),
            LLMTestCase(input="refund case 1", actual_output="answer 1"),
        ]

        results = _execute(cases, observed)

        self.assertEqual(broken.calls, 2)
        self.assertEqual(observed[0].snapshots[0]["score"], 0.91)
        failed = observed[1].snapshots[0]
        self.assertIsNone(failed["score"])
        self.assertIs(failed["success"], False)
        self.assertIn("invalid JSON", failed["error"])
        self.assertEqual(observed[1].snapshots[1]["score"], 0.4)
        self.assertIsNone(observed[1].snapshots[1]["error"])
        self.assertEqual(results[0].metrics_data[0].score, 0.91)
        self.assertIsNone(results[0].metrics_data[1].score)
        self.assertIs(results[0].metrics_data[1].success, False)
        self.assertIn("invalid JSON", results[0].metrics_data[1].error)
        self.assertEqual(results[0].metrics_data[2].score, 0.2)
        self.assertEqual(results[1].metrics_data[1].score, 0.4)
        self.assertIsNone(results[1].metrics_data[1].error)

        names = [metric.__name__ for metric in observed]
        recorder = _recorder(_goldens(), names=names)
        for ordinal in range(7):
            _seal(recorder, ordinal, answer=f"answer {ordinal}")
        recorder.capture_stage1(
            _export([f"refund case {ordinal}" for ordinal in range(7)], STARTED, STARTED),
            CAPTURED,
            export_finalized=False,
        )
        stored_results = [
            {
                "index": index,
                "input": case.input,
                "metrics": list(result.metrics_data),
            }
            for index, (case, result) in enumerate(zip(cases, results))
        ]
        from test_eval_persistence import _verdicts

        for ordinal in range(2, 7):
            stored_results.append(
                {
                    "index": ordinal,
                    "input": f"refund case {ordinal}",
                    "metrics": _verdicts(names, 0.5),
                }
            )
        recorder.apply_stage2(stored_results)
        with tempfile.TemporaryDirectory() as directory:
            commit_run(recorder.finish(**_timing()), directory)
            loaded = get_run(recorder.run_id, directory)

        self.assertEqual(loaded["status"], "completed")
        self.assertIsNone(loaded["failure"])
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][0]["score"], 0.91)
        stored = loaded["cases"][0]["stage2_metrics"][1]
        self.assertEqual(stored["name"], "Plan Adherence")
        self.assertIsNone(stored["score"])
        self.assertIs(stored["success"], False)
        self.assertIn("invalid JSON", stored["error"])
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][2]["score"], 0.2)
        self.assertEqual(loaded["cases"][1]["stage2_metrics"][1]["score"], 0.4)


if __name__ == "__main__":
    unittest.main()
