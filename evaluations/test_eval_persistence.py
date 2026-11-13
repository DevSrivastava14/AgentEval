"""Offline tests for wiring the run store into the evaluation runner.

Run from the repository root:

    python evaluations/test_eval_persistence.py

These tests build run records from fixtures. They do not import the refund
agent, DeepEval, or a model client, and they do not call eval_all.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluations"))

from eval_persistence import (  # noqa: E402
    EvaluationRun,
    RunNotSaved,
    close_suspended_iterator,
    commit_run,
    consume_until_break,
    default_store_root,
    new_run_id,
    plan_cases,
    read_export,
    saved_message,
    stage2_progress_rows,
    stored_trace_from_api,
    unsaved_message,
)
from run_store import (  # noqa: E402
    STAGE1_METRIC_NAMES,
    STAGE2_METRIC_NAMES,
    associate_stage1,
    get_run,
    list_runs,
    InvalidRunRecord,
    RunAlreadyExists,
)

PROMPT = "ab" * 32
STARTED = "2026-11-09T12:00:00+05:30"
CAPTURED = "2026-11-09T12:10:00+05:30"
FINISHED = "2026-11-09T12:20:00+05:30"
MARKER = "HIDDEN-REASONING"
FULL_METRICS = list(STAGE1_METRIC_NAMES + STAGE2_METRIC_NAMES)


class _Call:
    def __init__(self):
        self.tool_calls = [
            {
                "name": "get_user_purchase_history",
                "args": {"user": "user123"},
                "id": "call-1",
            }
        ]


def _goldens(count=7):
    return [
        {
            "input": f"refund case {ordinal}",
            "expected_output": "expected answer",
            "expected_tools": [
                {
                    "name": "get_user_purchase_history",
                    "arguments": {"user": "user123"},
                }
            ],
        }
        for ordinal in range(count)
    ]


def _configuration(names):
    metrics = []
    for name in names:
        item = {
            "name": name,
            "threshold": 0.9 if name == "Tool Correctness" else 0.8,
        }
        if name == "Tool Correctness":
            item["evaluation_params"] = ["input_parameters"]
        if name == "Answer Correctness [GEval]":
            item["evaluation_steps"] = [
                "Compare actual and expected answers for logical equivalence."
            ]
        metrics.append(item)
    return {
        "use_cache": False,
        "write_cache": False,
        "run_async": False,
        "inspect_after_run": False,
        "metrics": metrics,
    }


def _verdicts(names, score, *, error=None):
    verdicts = []
    for name in names:
        verdicts.append(
            {
                "name": name,
                "threshold": 0.9 if name == "Tool Correctness" else 0.8,
                "success": error is None,
                "score": None if error else score,
                "reason": "copied",
                "evaluation_model": "nvidia/nemotron-3-ultra-550b-a55b",
                "error": error,
            }
        )
    return verdicts


def _export(inputs, start, end):
    cases = []
    for index, text in enumerate(inputs):
        cases.append(
            {
                "input": text,
                "verboseLogs": MARKER,
                "metricsData": [
                    {
                        "name": name,
                        "threshold": 0.8,
                        "success": True,
                        "score": 0.25,
                        "reason": "stage-1 reason",
                        "evaluationModel": "stage-1-model",
                        "verboseLogs": MARKER,
                    }
                    for name in STAGE1_METRIC_NAMES
                ],
                "toolsCalled": [{"name": "get_user_purchase_history"}],
                "trace": {
                    "uuid": f"3089e7b4-248b-48a9-a53c-{index:012d}",
                    "status": "SUCCESS",
                    "startTime": start,
                    "endTime": end,
                    "llmSpans": [
                        {
                            "name": "ChatGroq",
                            "model": "openai/gpt-oss-120b",
                            "provider": "groq",
                            "status": "SUCCESS",
                            "startTime": start,
                            "endTime": end,
                            "inputTokenCount": 10,
                            "outputTokenCount": 4,
                            "input": {"messages": [{"reasoning_content": MARKER}]},
                            "output": {"messages": [{"content": MARKER}]},
                        }
                    ],
                    "toolSpans": [
                        {
                            "name": "get_user_purchase_history",
                            "status": "SUCCESS",
                            "startTime": start,
                            "endTime": end,
                            "input": {"user": "user123"},
                            "output": "book 23",
                        }
                    ],
                },
            }
        )
    return json.dumps({"testCases": cases}).encode("utf-8")


def _recorder(goldens, *, remaining_only=False, names=None):
    selected = list(FULL_METRICS if names is None else names)
    return EvaluationRun(
        run_id=new_run_id(),
        created_at=STARTED,
        started_at=STARTED,
        agent_clock_date="2026-11-09",
        remaining_only=remaining_only,
        configuration=_configuration(selected),
        agent={
            "provider": "groq",
            "model": "openai/gpt-oss-120b",
            "temperature": 0,
        },
        answer_formatter={
            "provider": "groq",
            "model": "openai/gpt-oss-120b",
            "response_format": "json_object",
        },
        judge={
            "provider": "nvidia",
            "model": "nvidia/nemotron-3-ultra-550b-a55b",
            "temperature": 0,
            "max_tokens": 4096,
            "timeout_seconds": 180,
            "max_retries": 3,
        },
        prompt_sha256=PROMPT,
        cases=plan_cases(goldens),
    )


def _seal(recorder, ordinal, answer="The book is eligible."):
    recorder.seal(
        ordinal,
        thread_id=f"thread-{ordinal}",
        answer=answer,
        conversation=False,
        messages=[_Call()],
        tools_called=[
            {
                "name": "get_user_purchase_history",
                "arguments": {"user": "user123"},
            }
        ],
    )


def _timing(judge_seconds=1.0):
    return {
        "finished_at": FINISHED,
        "agent_seconds": 2.0,
        "judge_seconds": judge_seconds,
        "total_seconds": 4.0,
    }


def _stage1_shaped_iterator(log, count):
    """Same control flow as evals_iterator: measure after yield, finalize after the loop."""

    def iterator():
        log.append("enter")
        for ordinal in range(count):
            try:
                log.append(f"yield {ordinal}")
                yield ordinal
                log.append(f"measured {ordinal}")
            finally:
                log.append(f"cleanup {ordinal}")
        log.append("finalize")

    return iterator()


def _stage2(recorder, names, score):
    results = []
    for ordinal in range(len(recorder.cases) - 1, -1, -1):
        case = recorder.cases[ordinal]
        if case["case_status"] != "agent_completed":
            continue
        results.append(
            {
                "index": ordinal,
                "input": case["input"],
                "metrics": _verdicts(names, score if isinstance(score, float) else score(ordinal)),
            }
        )
    recorder.apply_stage2(results)


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_completed_run_keeps_stage1_and_stage2_apart(self):
        recorder = _recorder(_goldens())
        for ordinal in range(7):
            _seal(recorder, ordinal, answer=f"answer {ordinal}")
        recorder.capture_stage1(
            _export([case["input"] for case in recorder.cases], STARTED, STARTED),
            CAPTURED,
        )
        _stage2(recorder, FULL_METRICS, lambda ordinal: (ordinal + 1) / 10)
        path = commit_run(recorder.finish(**_timing()), self.root)

        loaded = get_run(recorder.run_id, self.root)
        self.assertEqual(loaded["status"], "completed")
        self.assertIsNone(loaded["failure"])
        self.assertEqual(loaded["stage1"]["status"], "attached")
        self.assertEqual(loaded["stage1"]["attached_ordinals"], list(range(7)))
        self.assertEqual(loaded["cases"][0]["stage1_metrics"][0]["score"], 0.25)
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][0]["score"], 0.1)
        self.assertEqual(loaded["cases"][6]["stage2_metrics"][0]["score"], 0.7)
        self.assertEqual(
            [item["name"] for item in loaded["cases"][3]["stage2_metrics"]],
            FULL_METRICS,
        )
        stage1_scores = loaded["aggregates"]["stage1"][0]["scores"]
        stage2_scores = loaded["aggregates"]["stage2"][0]["scores"]
        self.assertEqual(stage1_scores, [0.25] * 7)
        self.assertEqual(stage2_scores, [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7])
        self.assertEqual(loaded["cases"][4]["stage2_tools_called"], [
            {"name": "get_user_purchase_history", "arguments": {"user": "user123"}}
        ])
        text = path.read_text(encoding="utf-8")
        self.assertNotIn(MARKER, text)
        self.assertNotIn("reasoning_content", text)
        self.assertIn("book 23", text)
        self.assertEqual(list_runs(self.root)[0]["sealed_cases"], 7)
        self.assertEqual(saved_message(path), f"Saved evaluation run {recorder.run_id} to {path}")

    def test_partial_agent_failure_preserves_sealed_cases(self):
        recorder = _recorder(_goldens())
        _seal(recorder, 0, answer="first answer stays")
        _seal(recorder, 1, answer="second answer stays")
        recorder.fail_agent(2, RuntimeError("catalog unavailable"))
        recorder.capture_stage1(
            _export(["refund case 0", "refund case 1"], STARTED, STARTED),
            CAPTURED,
        )
        path = commit_run(recorder.finish(**_timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertEqual(loaded["failure"]["phase"], "agent")
        self.assertEqual(loaded["failure"]["case_ordinal"], 2)
        self.assertEqual(loaded["stage1"]["status"], "attached")
        self.assertEqual(loaded["stage1"]["attached_ordinals"], [0, 1])
        self.assertEqual(loaded["cases"][0]["answer"], "first answer stays")
        self.assertEqual(loaded["cases"][0]["case_status"], "agent_completed")
        self.assertEqual(loaded["cases"][0]["tool_evidence"][0]["outcome"], "missing_result")
        self.assertEqual(loaded["cases"][0]["stage2_metrics"], [])
        self.assertEqual(loaded["cases"][1]["answer"], "second answer stays")
        self.assertEqual(loaded["cases"][2]["case_status"], "agent_failed")
        self.assertIsNone(loaded["cases"][2]["answer"])
        self.assertIsNone(loaded["cases"][2]["tool_evidence"])
        self.assertEqual(loaded["cases"][2]["error"]["error_type"], "RuntimeError")
        for ordinal in range(3, 7):
            self.assertEqual(loaded["cases"][ordinal]["case_status"], "not_run")
            self.assertEqual(loaded["cases"][ordinal]["input"], f"refund case {ordinal}")
            self.assertIsNone(loaded["cases"][ordinal]["answer"])
        self.assertEqual(loaded["aggregates"]["stage2"], [])
        self.assertEqual(loaded["aggregates"]["stage1"][0]["not_scored"], 5)
        self.assertTrue(path.is_file())

    def test_partial_rejection_keeps_the_sealed_answer(self):
        recorder = _recorder(_goldens())
        _seal(recorder, 0, answer="sealed answer stays")
        recorder.fail_agent(1, RuntimeError("catalog unavailable"))
        recorder.capture_stage1(
            _export(
                [f"refund case {ordinal}" for ordinal in range(7)],
                STARTED,
                STARTED,
            ),
            CAPTURED,
        )
        path = commit_run(recorder.finish(**_timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertEqual(loaded["stage1"]["status"], "rejected")
        self.assertEqual(loaded["stage1"]["reason"], "count_mismatch")
        self.assertEqual(loaded["cases"][0]["answer"], "sealed answer stays")
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertEqual(
            loaded["cases"][0]["tool_evidence"][0]["name"],
            "get_user_purchase_history",
        )
        self.assertEqual(loaded["cases"][1]["case_status"], "agent_failed")
        self.assertNotIn(MARKER, path.read_text(encoding="utf-8"))

    def test_failed_run_does_not_attach_a_stale_export(self):
        recorder = _recorder(_goldens())
        recorder.fail_agent(0, RuntimeError("catalog unavailable"))
        self.assertFalse(recorder.needs_stage1_export())
        recorder.capture_stage1(
            _export([f"refund case {ordinal}" for ordinal in range(7)], STARTED, STARTED),
            CAPTURED,
        )
        path = commit_run(recorder.finish(**_timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "failed")
        self.assertEqual(loaded["stage1"]["status"], "not_applicable")
        self.assertIsNone(loaded["stage1"]["source_sha256"])
        self.assertEqual(loaded["cases"][0]["case_status"], "agent_failed")
        self.assertIsNone(loaded["cases"][0]["tool_evidence"])
        self.assertIsNone(loaded["cases"][0]["answer"])
        for ordinal in range(1, 7):
            self.assertEqual(loaded["cases"][ordinal]["case_status"], "not_run")
            self.assertIsNone(loaded["cases"][ordinal]["answer"])
        self.assertNotIn("book 23", path.read_text(encoding="utf-8"))

    def test_judge_failure_keeps_answers_and_leaves_stage2_empty(self):
        recorder = _recorder(_goldens())
        for ordinal in range(7):
            _seal(recorder, ordinal, answer=f"kept {ordinal}")
        recorder.capture_stage1(
            _export([case["input"] for case in recorder.cases], STARTED, STARTED),
            CAPTURED,
        )
        recorder.fail_judge(RuntimeError("judge unavailable"))
        loaded_path = commit_run(recorder.finish(**_timing(0.5)), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertEqual(loaded["failure"]["phase"], "judge")
        self.assertIsNone(loaded["failure"]["case_ordinal"])
        self.assertEqual(loaded["stage1"]["status"], "attached")
        self.assertEqual(loaded["cases"][3]["answer"], "kept 3")
        self.assertEqual(loaded["cases"][3]["case_status"], "agent_completed")
        self.assertEqual(loaded["cases"][3]["stage2_metrics"], [])
        self.assertEqual(len(loaded["cases"][3]["stage1_metrics"]), 4)
        self.assertEqual(loaded["aggregates"]["stage2"], [])
        self.assertTrue(loaded_path.is_file())

    def test_rejected_stage1_still_saves_completed_stage2(self):
        recorder = _recorder(_goldens())
        for ordinal in range(7):
            _seal(recorder, ordinal)
        recorder.capture_stage1(
            _export(
                [case["input"] for case in recorder.cases],
                "2020-01-01T00:00:00+00:00",
                "2020-01-01T00:00:01+00:00",
            ),
            CAPTURED,
        )
        _stage2(recorder, FULL_METRICS, 0.5)
        path = commit_run(recorder.finish(**_timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "completed")
        self.assertEqual(loaded["stage1"]["status"], "rejected")
        self.assertEqual(loaded["stage1"]["reason"], "outside_window")
        self.assertEqual(len(loaded["stage1"]["source_sha256"]), 64)
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertIsNone(loaded["cases"][0]["stage1_trace"])
        self.assertEqual(loaded["cases"][0]["tool_evidence"][0]["name"], "get_user_purchase_history")
        self.assertEqual(len(loaded["cases"][0]["stage2_metrics"]), 7)
        self.assertNotIn(MARKER, path.read_text(encoding="utf-8"))

    def test_metric_error_remains_a_completed_run(self):
        recorder = _recorder(_goldens())
        for ordinal in range(7):
            _seal(recorder, ordinal)
        recorder.capture_stage1(
            _export([case["input"] for case in recorder.cases], STARTED, STARTED),
            CAPTURED,
        )
        results = []
        for ordinal in range(7):
            error = "schema mismatch" if ordinal == 0 else None
            results.append(
                {
                    "index": ordinal,
                    "input": f"refund case {ordinal}",
                    "metrics": _verdicts(FULL_METRICS, 0.5, error=error),
                }
            )
        recorder.apply_stage2(results)
        commit_run(recorder.finish(**_timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "completed")
        first = loaded["cases"][0]["stage2_metrics"][0]
        self.assertEqual(first["error"], "schema mismatch")
        self.assertIsNone(first["score"])
        self.assertFalse(first["success"])
        task = loaded["aggregates"]["stage2"][0]
        self.assertEqual(task["errors"], 1)
        self.assertIsNone(task["scores"][0])
        self.assertNotEqual(task["scores"][0], 0)

    def test_missing_stage1_export_is_not_saved(self):
        recorder = _recorder(_goldens())
        for ordinal in range(7):
            _seal(recorder, ordinal)
        self.assertTrue(recorder.needs_stage1_export())
        recorder.capture_stage1(None, CAPTURED)
        with self.assertRaises(RunNotSaved) as caught:
            recorder.finish(**_timing())
        self.assertIn("was not saved", unsaved_message(caught.exception))
        self.assertIn("could not be read", str(caught.exception))
        self.assertEqual(list(self.root.glob("*.json")), [])

    def test_remaining_only_ignores_stage1_bytes(self):
        names = list(STAGE2_METRIC_NAMES)
        recorder = _recorder(_goldens(), remaining_only=True, names=names)
        for ordinal in range(7):
            _seal(recorder, ordinal)
        self.assertFalse(recorder.needs_stage1_export())
        recorder.capture_stage1(
            _export([case["input"] for case in recorder.cases], STARTED, STARTED),
            CAPTURED,
        )
        _stage2(recorder, names, 0.4)
        path = commit_run(recorder.finish(**_timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "completed")
        self.assertTrue(loaded["runner"]["remaining_only"])
        self.assertEqual(loaded["stage1"]["status"], "not_applicable")
        self.assertIsNone(loaded["stage1"]["source_sha256"])
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertIsNone(loaded["cases"][0]["stage1_trace"])
        self.assertEqual(
            [item["name"] for item in loaded["cases"][0]["stage2_metrics"]],
            names,
        )
        self.assertEqual(loaded["aggregates"]["stage1"], [])
        self.assertNotIn("book 23", path.read_text(encoding="utf-8"))

    def test_a_second_save_is_not_described_as_saved(self):
        recorder = _recorder(_goldens())
        recorder.fail_agent(0, RuntimeError("catalog unavailable"))
        recorder.capture_stage1(None, None)
        run = recorder.finish(**_timing(None))
        path = commit_run(run, self.root)
        with self.assertRaises(RunAlreadyExists) as caught:
            commit_run(run, self.root)
        message = unsaved_message(caught.exception)
        self.assertIn("was not saved", message)
        self.assertFalse(message.startswith("Saved evaluation run"))
        self.assertTrue(saved_message(path).startswith("Saved evaluation run"))
        run_files = [
            item for item in self.root.glob("*.json") if item.name != "index.json"
        ]
        self.assertEqual(run_files, [path])

    def test_read_export_leaves_a_missing_file_missing(self):
        missing = self.root / "absent.json"
        self.assertIsNone(read_export(missing))
        self.assertFalse(missing.exists())
        present = self.root / "export.json"
        payload = b'{"testCases":[]}'
        present.write_bytes(payload)
        self.assertEqual(read_export(present), payload)

    def test_default_store_root_is_the_repo_directory_and_is_not_created(self):
        root = default_store_root()
        existed = root.exists()
        self.assertEqual(default_store_root(), root)
        self.assertEqual(root.name, "evaluation_runs")
        self.assertEqual(root.parent, ROOT)
        self.assertEqual(root.exists(), existed)

    def test_completed_generator_finalizes_before_stage1_capture(self):
        log = []
        seen = []

        def on_item(index, item):
            seen.append((index, item))
            return True

        finalized = consume_until_break(_stage1_shaped_iterator(log, 3), on_item)
        log.append("capture")

        self.assertTrue(finalized)
        self.assertEqual(seen, [(1, 0), (2, 1), (3, 2)])
        self.assertLess(log.index("finalize"), log.index("capture"))
        self.assertEqual(
            [entry for entry in log if entry.startswith("measured")],
            ["measured 0", "measured 1", "measured 2"],
        )

    def test_interrupted_generator_does_not_finalize_before_stage1_capture(self):
        log = []

        def on_item(index, item):
            log.append(f"consume {item}")
            return index < 2

        iterator = _stage1_shaped_iterator(log, 3)
        finalized = consume_until_break(iterator, on_item)
        log.append("capture")

        self.assertFalse(finalized)
        self.assertEqual(inspect.getgeneratorstate(iterator), inspect.GEN_CLOSED)
        self.assertNotIn("finalize", log)
        self.assertIn("measured 0", log)
        self.assertNotIn("measured 1", log)
        self.assertLess(log.index("cleanup 1"), log.index("capture"))
        self.assertEqual(
            log,
            [
                "enter",
                "yield 0",
                "consume 0",
                "measured 0",
                "cleanup 0",
                "yield 1",
                "consume 1",
                "cleanup 1",
                "capture",
            ],
        )

    def test_break_leaves_a_referenced_generator_unfinalized(self):
        log = []
        iterator = _stage1_shaped_iterator(log, 2)
        for index, _item in enumerate(iterator, start=1):
            if index == 1:
                break

        self.assertEqual(inspect.getgeneratorstate(iterator), inspect.GEN_SUSPENDED)
        self.assertNotIn("finalize", log)
        self.assertNotIn("cleanup 0", log)
        close_suspended_iterator(iterator)
        self.assertEqual(inspect.getgeneratorstate(iterator), inspect.GEN_CLOSED)
        self.assertIn("cleanup 0", log)
        self.assertNotIn("finalize", log)
        close_suspended_iterator(iterator)
        self.assertNotIn("finalize", log)

    def test_a_list_iterator_break_does_not_need_generator_close(self):
        seen = []

        def stop(_index, item):
            seen.append(item)
            return False

        self.assertFalse(consume_until_break(["only"], stop))
        self.assertEqual(seen, ["only"])
        self.assertTrue(consume_until_break(["a", "b"], lambda _index, _item: True))

    def test_partial_run_rejects_a_stale_export_when_the_iterator_did_not_finalize(self):
        stale = _export(["refund case 0"], STARTED, STARTED)
        control = _recorder(_goldens())
        _seal(control, 0, answer="kept answer")
        control.fail_agent(1, RuntimeError("agent failed"))
        association = associate_stage1(
            stale,
            control.cases,
            {"started_at": STARTED, "captured_at": CAPTURED},
        )
        self.assertEqual(association["status"], "attached")
        control.capture_stage1(stale, CAPTURED)
        self.assertEqual(control.stage1["status"], "attached")
        self.assertEqual(control.cases[0]["stage1_metrics"][0]["score"], 0.25)

        recorder = _recorder(_goldens())
        _seal(recorder, 0, answer="kept answer")
        recorder.fail_agent(1, RuntimeError("agent failed"))
        recorder.capture_stage1(stale, CAPTURED, export_finalized=False)
        path = commit_run(recorder.finish(**_timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)
        text = path.read_text(encoding="utf-8")

        self.assertEqual(loaded["status"], "partial")
        self.assertEqual(loaded["failure"]["phase"], "agent")
        self.assertEqual(loaded["failure"]["case_ordinal"], 1)
        self.assertEqual(loaded["stage1"]["status"], "rejected")
        self.assertEqual(loaded["stage1"]["reason"], "iterator_not_finalized")
        self.assertEqual(
            loaded["stage1"]["source_sha256"],
            hashlib.sha256(stale).hexdigest(),
        )
        self.assertEqual(loaded["stage1"]["attached_ordinals"], [])
        self.assertIsNone(loaded["stage1"]["tool_alignment"])
        self.assertEqual(loaded["cases"][0]["answer"], "kept answer")
        self.assertEqual(loaded["cases"][0]["case_status"], "agent_completed")
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertIsNone(loaded["cases"][0]["stage1_trace"])
        self.assertEqual(
            loaded["cases"][0]["tool_evidence"][0]["name"],
            "get_user_purchase_history",
        )
        self.assertEqual(loaded["cases"][1]["case_status"], "agent_failed")
        for ordinal in range(2, 7):
            self.assertEqual(loaded["cases"][ordinal]["case_status"], "not_run")
        self.assertNotIn(MARKER, text)
        self.assertNotIn("book 23", text)
        self.assertNotIn("stage-1 reason", text)

    def test_partial_run_without_an_export_is_not_saved(self):
        recorder = _recorder(_goldens())
        _seal(recorder, 0, answer="kept answer")
        recorder.fail_agent(1, RuntimeError("agent failed"))
        recorder.capture_stage1(None, CAPTURED, export_finalized=False)
        with self.assertRaises(RunNotSaved) as caught:
            recorder.finish(**_timing(None))
        self.assertIn("could not be read", str(caught.exception))
        self.assertIn("was not saved", unsaved_message(caught.exception))
        self.assertEqual(list(self.root.glob("*.json")), [])
        self.assertEqual(recorder.cases[0]["answer"], "kept answer")
        self.assertIsNone(recorder.stage1)

    def test_remaining_only_ignores_an_unfinalized_export(self):
        names = list(STAGE2_METRIC_NAMES)
        recorder = _recorder(_goldens(), remaining_only=True, names=names)
        _seal(recorder, 0, answer="kept answer")
        recorder.fail_agent(1, RuntimeError("agent failed"))
        recorder.capture_stage1(
            _export(["refund case 0"], STARTED, STARTED),
            CAPTURED,
            export_finalized=False,
        )
        path = commit_run(recorder.finish(**_timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertTrue(loaded["runner"]["remaining_only"])
        self.assertEqual(loaded["stage1"]["status"], "not_applicable")
        self.assertIsNone(loaded["stage1"]["source_sha256"])
        self.assertIsNone(loaded["stage1"]["reason"])
        self.assertEqual(loaded["cases"][0]["answer"], "kept answer")
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertNotIn("book 23", path.read_text(encoding="utf-8"))

    def test_iterator_failure_after_a_sealed_case_persists_a_partial_run(self):
        recorder = _recorder(_goldens())
        seen = []

        def iterator():
            yield "refund case 0"
            seen.append("measured")
            raise RuntimeError("trace metric exhausted")
            yield "refund case 1"

        def on_item(index, _item):
            _seal(recorder, index - 1, answer="kept answer")
            return True

        with self.assertRaises(RuntimeError):
            consume_until_break(iterator(), on_item)
        self.assertEqual(seen, ["measured"])
        recorder.fail_trace(RuntimeError("trace metric exhausted"))
        recorder.capture_stage1(None, None)
        commit_run(recorder.finish(**_timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertNotEqual(loaded["status"], "completed")
        self.assertEqual(loaded["failure"]["phase"], "judge")
        self.assertEqual(loaded["failure"]["error_type"], "RuntimeError")
        self.assertIsNone(loaded["failure"]["case_ordinal"])
        self.assertEqual(loaded["cases"][0]["case_status"], "agent_completed")
        self.assertEqual(loaded["cases"][0]["answer"], "kept answer")
        self.assertEqual(
            loaded["cases"][0]["tool_evidence"][0]["name"],
            "get_user_purchase_history",
        )
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertEqual(loaded["cases"][0]["stage2_metrics"], [])
        self.assertEqual(loaded["cases"][1]["case_status"], "not_run")
        self.assertEqual(loaded["stage1"]["status"], "rejected")
        self.assertEqual(loaded["stage1"]["reason"], "iterator_failed")
        self.assertIsNone(loaded["stage1"]["source_sha256"])
        self.assertEqual(loaded["stage1"]["attached_ordinals"], [])

    def test_iterator_failure_keeps_a_real_export_hash_without_scores(self):
        recorder = _recorder(_goldens())
        _seal(recorder, 0, answer="kept answer")
        payload = _export(["refund case 0"], STARTED, STARTED)
        recorder.fail_trace(RuntimeError("trace metric exhausted"))
        recorder.capture_stage1(payload, CAPTURED, export_finalized=False)
        commit_run(recorder.finish(**_timing(None)), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertEqual(loaded["failure"]["phase"], "judge")
        self.assertEqual(loaded["cases"][0]["answer"], "kept answer")
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertEqual(loaded["stage1"]["status"], "rejected")
        self.assertEqual(loaded["stage1"]["reason"], "iterator_not_finalized")
        self.assertEqual(
            loaded["stage1"]["source_sha256"],
            hashlib.sha256(payload).hexdigest(),
        )

    def test_iterator_error_before_a_sealed_case_is_not_saved(self):
        recorder = _recorder(_goldens())

        def iterator():
            raise RuntimeError("before any case")
            yield "refund case 0"

        def on_item(_index, _item):
            raise AssertionError("no case was yielded")

        with self.assertRaises(RuntimeError):
            consume_until_break(iterator(), on_item)
        self.assertFalse(recorder.has_sealed_case())
        self.assertTrue(all(case["case_status"] == "not_run" for case in recorder.cases))
        self.assertEqual(list(self.root.glob("*.json")), [])

    def test_agent_and_trace_failures_use_different_phases(self):
        agent_run = _recorder(_goldens())
        agent_run.fail_agent(0, RuntimeError("agent boom"))
        self.assertEqual(agent_run.failure["phase"], "agent")
        self.assertEqual(agent_run.failure["case_ordinal"], 0)
        self.assertEqual(agent_run.cases[0]["case_status"], "agent_failed")
        self.assertIsNone(agent_run.cases[0]["answer"])

        trace_run = _recorder(_goldens())
        _seal(trace_run, 0, answer="kept answer")
        trace_run.fail_trace(RuntimeError("trace boom"))
        self.assertEqual(trace_run.failure["phase"], "judge")
        self.assertIsNone(trace_run.failure["case_ordinal"])
        self.assertEqual(trace_run.cases[0]["case_status"], "agent_completed")
        self.assertEqual(trace_run.cases[0]["answer"], "kept answer")

    def test_stage2_failure_preserves_earlier_verdicts_and_stays_partial(self):
        names = list(FULL_METRICS[:2])
        recorder = _recorder(_goldens(), names=names)
        for ordinal in range(3):
            _seal(recorder, ordinal, answer=f"answer {ordinal}")
        recorder.capture_stage1(
            _export(["refund case 0", "refund case 1", "refund case 2"], STARTED, STARTED),
            CAPTURED,
            export_finalized=False,
        )
        first = _verdicts([names[0]], 0.91)[0]
        second = _verdicts([names[1]], 0.4)[0]
        failed = {
            "name": names[1],
            "threshold": 0.8,
            "success": None,
            "score": None,
            "reason": None,
            "evaluation_model": None,
            "error": "RateLimitError: too many requests",
        }
        rows = stage2_progress_rows(
            [
                {
                    "snapshots": [first, first],
                    "failed_at": None,
                    "error_verdict": failed,
                },
                {
                    "snapshots": [second],
                    "failed_at": 1,
                    "error_verdict": failed,
                },
            ],
            3,
        )
        recorder.record_stage2_progress(rows, RuntimeError("too many requests"))
        commit_run(recorder.finish(**_timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertNotEqual(loaded["status"], "completed")
        self.assertEqual(loaded["failure"]["phase"], "judge")
        self.assertEqual(loaded["cases"][0]["case_status"], "completed")
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][0]["score"], 0.91)
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][1]["score"], 0.4)
        self.assertEqual(loaded["cases"][1]["case_status"], "judge_failed")
        self.assertEqual(loaded["cases"][1]["answer"], "answer 1")
        self.assertEqual(loaded["cases"][1]["stage2_metrics"][0]["score"], 0.91)
        failed_metric = loaded["cases"][1]["stage2_metrics"][1]
        self.assertIsNone(failed_metric["score"])
        self.assertIsNone(failed_metric["success"])
        self.assertEqual(failed_metric["error"], "RateLimitError: too many requests")
        self.assertEqual(loaded["cases"][1]["error"]["error_type"], "RuntimeError")
        self.assertEqual(loaded["cases"][2]["case_status"], "agent_completed")
        self.assertEqual(loaded["cases"][2]["stage2_metrics"], [])
        self.assertEqual(loaded["cases"][2]["answer"], "answer 2")

    def test_case_timeout_keeps_finished_verdicts_and_is_not_completed(self):
        names = list(FULL_METRICS)
        recorder = _recorder(_goldens(), names=names)
        for ordinal in range(3):
            _seal(recorder, ordinal, answer=f"answer {ordinal}")
        recorder.capture_stage1(
            _export(["refund case 0", "refund case 1", "refund case 2"], STARTED, STARTED),
            CAPTURED,
            export_finalized=False,
        )
        finished = _verdicts([names[0]], 0.7)[0]
        finished["success"] = False
        rows = stage2_progress_rows(
            [
                {
                    "snapshots": [finished],
                    "failed_at": None,
                    "error_verdict": {
                        "name": names[0],
                        "threshold": 0.8,
                        "success": None,
                        "score": None,
                        "reason": None,
                        "evaluation_model": None,
                        "error": "should not replace the finished verdict",
                    },
                }
            ]
            + [
                {
                    "snapshots": [],
                    "failed_at": None,
                    "error_verdict": {
                        "name": name,
                        "threshold": 0.8,
                        "success": None,
                        "score": None,
                        "reason": None,
                        "evaluation_model": None,
                        "error": "case timed out",
                    },
                }
                for name in names[1:]
            ],
            3,
        )
        recorder.record_stage2_progress(
            rows,
            TimeoutError(
                "call timed out after 180s (per attempt). "
                "Increase DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE "
                "(None disables) or reduce work per attempt."
            ),
        )
        commit_run(recorder.finish(**_timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertNotEqual(loaded["status"], "completed")
        self.assertEqual(loaded["failure"]["phase"], "judge")
        self.assertEqual(loaded["failure"]["error_type"], "TimeoutError")
        self.assertEqual(loaded["cases"][0]["case_status"], "judge_failed")
        self.assertEqual(len(loaded["cases"][0]["stage2_metrics"]), 1)
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][0]["name"], names[0])
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][0]["score"], 0.7)
        self.assertIs(loaded["cases"][0]["stage2_metrics"][0]["success"], False)
        self.assertIsNone(loaded["cases"][0]["stage2_metrics"][0]["error"])
        self.assertEqual(loaded["cases"][0]["error"]["error_type"], "TimeoutError")
        self.assertEqual(loaded["cases"][1]["case_status"], "agent_completed")
        self.assertEqual(loaded["cases"][1]["stage2_metrics"], [])
        self.assertEqual(loaded["cases"][2]["case_status"], "agent_completed")
        stage2 = loaded["aggregates"]["stage2"]
        self.assertEqual([metric["name"] for metric in stage2], [names[0]])
        self.assertEqual(stage2[0]["passes"], 0)
        self.assertEqual(stage2[0]["fails"], 1)
        self.assertEqual(stage2[0]["errors"], 0)

    def test_a_failed_metric_cannot_keep_a_fabricated_score(self):
        names = list(FULL_METRICS[:2])
        recorder = _recorder(_goldens(), names=names)
        _seal(recorder, 0)
        fabricated = {
            "name": names[0],
            "threshold": 0.8,
            "success": None,
            "score": 0.2,
            "reason": None,
            "evaluation_model": None,
            "error": "RateLimitError: too many requests",
        }
        with self.assertRaises(ValueError):
            recorder.record_stage2_progress([[fabricated]], RuntimeError("too many requests"))
        self.assertEqual(recorder.cases[0]["stage2_metrics"], [])

    def test_one_evaluation_copies_trace_metrics_without_judging_them_again(self):
        names = list(FULL_METRICS)
        goldens = _goldens()
        recorder = _recorder(goldens, names=names)
        exported = json.loads(
            _export([golden["input"] for golden in goldens], STARTED, STARTED).decode("utf-8")
        )
        results = []
        for ordinal, golden in enumerate(goldens):
            _seal(recorder, ordinal, answer=f"answer {ordinal}")
            trace = stored_trace_from_api(exported["testCases"][ordinal]["trace"])
            self.assertIsNotNone(trace)
            recorder.remember_trace(ordinal, trace)
            results.append(
                {
                    "index": ordinal,
                    "input": golden["input"],
                    "metrics": _verdicts(names, 0.4),
                }
            )
        recorder.apply_stage2(results)
        stage2_scores = [
            metric["score"] for metric in recorder.cases[0]["stage2_metrics"]
        ]
        recorder.attach_collected_traces()
        commit_run(recorder.finish(**_timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "completed")
        self.assertEqual(
            [metric["name"] for metric in loaded["cases"][0]["stage2_metrics"]],
            names,
        )
        self.assertEqual(
            [metric["name"] for metric in loaded["cases"][0]["stage1_metrics"]],
            list(STAGE1_METRIC_NAMES),
        )
        self.assertEqual(
            [metric["score"] for metric in loaded["cases"][0]["stage1_metrics"]],
            stage2_scores[:4],
        )
        self.assertEqual(loaded["stage1"]["status"], "attached")
        self.assertEqual(loaded["stage1"]["tool_alignment"], "matched")
        self.assertEqual(
            loaded["cases"][0]["stage1_trace"]["tool_spans"][0]["name"],
            "get_user_purchase_history",
        )
        self.assertEqual(len(loaded["aggregates"]["stage2"]), 7)
        self.assertEqual(len(loaded["aggregates"]["stage1"]), 4)
        for name in names:
            aggregate = next(
                item for item in loaded["aggregates"]["stage2"] if item["name"] == name
            )
            self.assertEqual(aggregate["scores"], [0.4] * len(goldens))

    def test_an_agent_failure_keeps_earlier_cases_after_the_one_evaluation(self):
        names = list(FULL_METRICS)
        recorder = _recorder(_goldens(), names=names)
        _seal(recorder, 0, answer="answer 0")
        exported = json.loads(
            _export(["refund case 0"], STARTED, STARTED).decode("utf-8")
        )
        recorder.remember_trace(
            0, stored_trace_from_api(exported["testCases"][0]["trace"])
        )
        recorder.fail_agent(1, RuntimeError("agent stopped"))
        recorder.apply_stage2(
            [{"index": 0, "input": "refund case 0", "metrics": _verdicts(names, 0.4)}]
        )
        recorder.attach_collected_traces()
        commit_run(recorder.finish(**_timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertEqual(loaded["failure"]["phase"], "agent")
        self.assertEqual(loaded["failure"]["error_type"], "RuntimeError")
        self.assertEqual(len(loaded["cases"][0]["stage2_metrics"]), 7)
        self.assertEqual(len(loaded["cases"][0]["stage1_metrics"]), 4)
        self.assertEqual(loaded["cases"][1]["case_status"], "agent_failed")
        self.assertEqual(loaded["cases"][1]["stage2_metrics"], [])
        self.assertEqual(loaded["stage1"]["status"], "attached")

    def test_missing_trace_evidence_is_rejected_and_the_run_stays_partial(self):
        names = list(FULL_METRICS)
        recorder = _recorder(_goldens(), names=names)
        for ordinal in range(3):
            _seal(recorder, ordinal, answer=f"answer {ordinal}")
        recorder.remember_trace(0, None)
        finished = _verdicts([names[0]], 0.7)[0]
        finished["success"] = False
        recorder.record_stage2_progress(
            [[finished], [], []],
            TimeoutError("call timed out after 180s (per attempt)."),
        )
        recorder.attach_collected_traces()
        commit_run(recorder.finish(**_timing()), self.root)
        loaded = get_run(recorder.run_id, self.root)

        self.assertEqual(loaded["status"], "partial")
        self.assertNotEqual(loaded["status"], "completed")
        self.assertEqual(loaded["stage1"]["status"], "rejected")
        self.assertEqual(loaded["stage1"]["reason"], "trace_metrics_incomplete")
        self.assertEqual(len(loaded["stage1"]["source_sha256"]), 64)
        self.assertEqual(loaded["cases"][0]["stage1_metrics"], [])
        self.assertIsNone(loaded["cases"][0]["stage1_trace"])
        self.assertEqual(loaded["cases"][0]["stage2_metrics"][0]["score"], 0.7)
        self.assertEqual(loaded["cases"][1]["stage2_metrics"], [])

    def test_a_short_plan_is_rejected_before_writing(self):
        recorder = _recorder(_goldens(6))
        recorder.fail_agent(0, RuntimeError("stop"))
        recorder.capture_stage1(None, None)
        with self.assertRaises(InvalidRunRecord):
            recorder.finish(**_timing(None))
        self.assertEqual(list(self.root.glob("*.json")), [])


if __name__ == "__main__":
    unittest.main()
