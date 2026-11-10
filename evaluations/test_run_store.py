"""Offline tests for AgentEval run storage.

Run from the repository root:

    python evaluations/test_run_store.py

This does not call the refund agent, DeepEval, Groq, NVIDIA, or a model.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluations"))

from run_store import (  # noqa: E402
    CONTENT_LIMIT,
    CONTENT_PREFIX,
    PLANNED_CASES,
    SCHEMA_VERSION,
    STAGE1_METRIC_NAMES,
    _normalize_token_count,
    associate_stage1,
    compute_aggregates,
    get_run,
    list_runs,
    new_run_id,
    save_run,
    validate_run,
    InvalidRunId,
    InvalidRunRecord,
    RunAlreadyExists,
    RunNotFound,
    UnsupportedSchema,
)
from trace_evidence import OUTCOMES as TRACE_OUTCOMES  # noqa: E402
from run_store import OUTCOMES  # noqa: E402

PROMPT_SHA = "ab" * 32
STARTED = "2026-11-09T12:00:00+05:30"
CAPTURED = "2026-11-09T12:10:00+05:30"
MARKER = "HIDDEN-REASONING"


def _metric(name, threshold, score, *, success=True, error=None, reason="copied"):
    return {
        "name": name,
        "threshold": threshold,
        "success": success,
        "score": score,
        "reason": reason,
        "evaluation_model": "nvidia/nemotron-3-ultra-550b-a55b",
        "error": error,
    }


def _config(names):
    metrics = []
    for name in names:
        item = {"name": name, "threshold": 0.9 if name == "Tool Correctness" else 0.8}
        if name == "Tool Correctness":
            item["evaluation_params"] = ["INPUT_PARAMETERS"]
        if name == "Answer Correctness [GEval]":
            item["evaluation_steps"] = [
                "Compare actual and expected answers for logical equivalence.",
                "Check refund eligibility, requested items, and amounts.",
                "Accept different wording when the decision is equivalent.",
            ]
        metrics.append(item)
    return metrics


def _evidence(content=None, status=None, outcome="missing_result"):
    return {
        "order": 0,
        "name": "get_user_purchase_history",
        "tool_call_id": "call-1",
        "arguments": {"user": "user123"},
        "content": content,
        "status": status,
        "outcome": outcome,
        "result_name": None,
        "result_observed": False,
        "matched": False,
    }


def _trace(score=0.2):
    return {
        "uuid": "3089e7b4-248b-48a9-a53c-d5001c32fa53",
        "status": "SUCCESS",
        "start_time": STARTED,
        "end_time": CAPTURED,
        "llm_spans": [
            {
                "name": "ChatGroq",
                "model": "openai/gpt-oss-120b",
                "provider": "groq",
                "status": "SUCCESS",
                "start_time": STARTED,
                "end_time": CAPTURED,
                "input_token_count": 10,
                "output_token_count": 4,
            }
        ],
        "tool_spans": [
            {
                "name": "get_user_purchase_history",
                "status": "SUCCESS",
                "start_time": STARTED,
                "end_time": CAPTURED,
                "arguments": {"user": "user123"},
                "content": "book 23",
            }
        ],
    }


def _case(ordinal, status, verdicts, *, stage1=None, evidence=None, answer="The book is eligible."):
    sealed = status in {"agent_completed", "judge_failed", "completed"}
    return {
        "ordinal": ordinal,
        "record_id": None,
        "case_status": status,
        "input": f"refund case {ordinal}",
        "expected_output": "expected answer",
        "expected_tools": [{"name": "get_user_purchase_history", "arguments": {"user": "user123"}}],
        "thread_id": f"thread-{ordinal}" if sealed else None,
        "answer": answer if sealed else None,
        "conversation": False if sealed else None,
        "error": (
            {"error_type": "RuntimeError", "error_message": "catalog unavailable"}
            if status in {"agent_failed", "judge_failed"}
            else None
        ),
        "tool_evidence": evidence if sealed else None,
        "stage2_tools_called": (
            [{"name": "get_user_purchase_history", "arguments": {"user": "user123"}}]
            if sealed
            else None
        ),
        "stage1_metrics": stage1 or [],
        "stage2_metrics": verdicts,
        "stage1_trace": _trace() if stage1 else None,
    }


def _plan(cases):
    """Keep the supplied prefix and represent every remaining golden as not_run."""
    planned = list(cases)
    if [case["ordinal"] for case in planned] != list(range(len(planned))):
        raise AssertionError("fixture ordinals must be a prefix")
    while len(planned) < PLANNED_CASES:
        planned.append(_case(len(planned), "not_run", []))
    if len(planned) != PLANNED_CASES:
        raise AssertionError("fixture has more than 7 cases")
    return planned


def _canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _association_plan(sealed_count):
    cases = []
    for ordinal in range(PLANNED_CASES):
        if ordinal < sealed_count:
            cases.append(
                {
                    "ordinal": ordinal,
                    "case_status": "agent_completed",
                    "input": f"refund case {ordinal}",
                    "tool_evidence": [_evidence()],
                }
            )
        else:
            cases.append(
                {
                    "ordinal": ordinal,
                    "case_status": "not_run",
                    "input": f"refund case {ordinal}",
                }
            )
    return cases


def _shell(cases, *, status, remaining_only, stage1, failure, created_at=None, run_id=None):
    if len(cases) != PLANNED_CASES:
        raise AssertionError("a stored run fixture must contain 7 cases")
    names = []
    for case in cases:
        for metric in case["stage1_metrics"] + case["stage2_metrics"]:
            if metric["name"] not in names:
                names.append(metric["name"])
    if not names:
        names = ["Tool Correctness"]
    run = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id or new_run_id(),
        "created_at": created_at or "2026-11-09T12:40:00+05:30",
        "status": status,
        "failure": failure,
        "runner": {
            "entrypoint": "evaluations/eval_all.py",
            "remaining_only": remaining_only,
        },
        "agent_clock_date": "2026-11-09",
        "dataset": {
            "id": "original-seven-goldens",
            "version": None,
            "case_count": len(cases),
            "dataset_v1_used": False,
            "reference_date": None,
        },
        "agent": {"provider": "groq", "model": "openai/gpt-oss-120b", "temperature": 0},
        "answer_formatter": {
            "provider": "groq",
            "model": "openai/gpt-oss-120b",
            "response_format": "json_object",
        },
        "judge": {
            "provider": "nvidia",
            "model": "nvidia/nemotron-3-ultra-550b-a55b",
            "temperature": 0,
            "max_tokens": 4096,
            "timeout_seconds": 180,
            "max_retries": 3,
        },
        "prompt": {"version": None, "sha256": PROMPT_SHA},
        "configuration": {
            "use_cache": False,
            "write_cache": False,
            "run_async": False,
            "inspect_after_run": False,
            "metrics": _config(names),
        },
        "timing": {
            "started_at": STARTED,
            "finished_at": CAPTURED,
            "agent_seconds": 120.0,
            "judge_seconds": None if status != "completed" else 30.0,
            "total_seconds": 150.0,
        },
        "stage1": stage1,
        "cases": cases,
        "aggregates": compute_aggregates(cases),
    }
    return run


def _stage1_header(status="not_applicable"):
    if status == "attached":
        return {
            "status": "attached",
            "source_sha256": PROMPT_SHA,
            "attached_ordinals": [0],
            "reason": None,
            "tool_alignment": "matched",
        }
    if status == "rejected":
        return {
            "status": "rejected",
            "source_sha256": PROMPT_SHA,
            "attached_ordinals": [],
            "reason": "outside_window",
            "tool_alignment": None,
        }
    return {
        "status": "not_applicable",
        "source_sha256": None,
        "attached_ordinals": [],
        "reason": None,
        "tool_alignment": None,
    }


def _completed_run(**overrides):
    verdict = _metric("Tool Correctness", 0.9, 1.0)
    cases = [
        _case(ordinal, "completed", [verdict], evidence=[_evidence()])
        for ordinal in range(PLANNED_CASES)
    ]
    run = _shell(
        cases,
        status="completed",
        remaining_only=True,
        stage1=_stage1_header(),
        failure=None,
    )
    run.update(overrides)
    if "cases" in overrides or "configuration" in overrides:
        run["aggregates"] = compute_aggregates(run["cases"])
    return run


def _export(
    inputs,
    start,
    *,
    end=None,
    metric_names=None,
    tool_name="get_user_purchase_history",
    output="book 23",
    input_tokens=10,
    output_tokens=4,
):
    end = start if end is None else end
    metric_names = list(metric_names or STAGE1_METRIC_NAMES)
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
                        "evaluationModel": "nvidia/nemotron-3-ultra-550b-a55b",
                        "verboseLogs": MARKER,
                    }
                    for name in metric_names
                ],
                "toolsCalled": [{"name": tool_name}],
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
                            "inputTokenCount": input_tokens,
                            "outputTokenCount": output_tokens,
                            "input": {"messages": [{"reasoning_content": MARKER}]},
                            "output": {"messages": [{"content": MARKER}]},
                        }
                    ],
                    "toolSpans": [
                        {
                            "name": tool_name,
                            "status": "SUCCESS",
                            "startTime": start,
                            "endTime": end,
                            "input": {"user": "user123"},
                            "output": output,
                        }
                    ],
                },
            }
        )
    return json.dumps({"testCases": cases}).encode("utf-8")


def _window():
    return {"started_at": STARTED, "captured_at": CAPTURED}


class RunStoreTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)

    def tearDown(self):
        self._temporary.cleanup()

    def test_imports_do_not_load_model_clients(self):
        forbidden = [
            name
            for name in sys.modules
            if name == "deepeval"
            or name.startswith("deepeval.")
            or name.startswith("langchain")
            or "groq" in name
            or name == "openai"
        ]
        self.assertEqual(forbidden, [])
        self.assertEqual(OUTCOMES, TRACE_OUTCOMES)

    def test_new_run_id_is_a_lowercase_uuid4(self):
        first = new_run_id()
        second = new_run_id()
        self.assertNotEqual(first, second)
        validate_run_id = __import__("run_store", fromlist=["RUN_ID_RE"]).RUN_ID_RE
        self.assertIsNotNone(validate_run_id.fullmatch(first))

    def test_round_trip_preserves_the_run_and_missing_evidence(self):
        run = _completed_run()
        self.assertIs(validate_run(run), run)
        save_run(run, self.root)
        loaded = get_run(run["run_id"], self.root)
        self.assertEqual(loaded, run)
        evidence = loaded["cases"][0]["tool_evidence"][0]
        self.assertEqual(evidence["outcome"], "missing_result")
        self.assertIsNone(evidence["status"])
        self.assertIsNone(evidence["content"])
        self.assertNotIn("reasoning_content", json.dumps(loaded))

    def test_history_lists_newest_first(self):
        older = _completed_run(created_at="2026-11-09T12:00:00+05:30")
        newer = _completed_run(created_at="2026-11-09T13:00:00+05:30")
        save_run(newer, self.root)
        save_run(older, self.root)
        listed = list_runs(self.root)
        self.assertEqual([item["run_id"] for item in listed], [newer["run_id"], older["run_id"]])
        self.assertEqual(
            set(listed[0]),
            {
                "run_id",
                "created_at",
                "status",
                "dataset_id",
                "case_count",
                "sealed_cases",
                "schema_version",
            },
        )
        self.assertEqual(listed[0]["sealed_cases"], PLANNED_CASES)
        self.assertEqual(listed[0]["case_count"], PLANNED_CASES)
        self.assertNotIn("answer", listed[0])

    def test_invalid_ids_and_malformed_records_are_rejected(self):
        valid = new_run_id()
        for run_id in (valid.upper(), "../" + valid, valid + "/extra", "not-a-uuid"):
            with self.assertRaises(InvalidRunId):
                save_run({"run_id": run_id}, self.root)
        self.assertEqual(list(self.root.glob("*")), [])

        run = _completed_run()
        run["schema_version"] = "agenteval-run-v0"
        with self.assertRaises(UnsupportedSchema):
            validate_run(run)

        run = _completed_run()
        run["unexpected"] = True
        with self.assertRaises(InvalidRunRecord):
            validate_run(run)

        run = _completed_run()
        run["dataset"]["dataset_v1_used"] = True
        with self.assertRaises(InvalidRunRecord):
            validate_run(run)

        run = _completed_run()
        run["failure"] = {
            "phase": "judge",
            "case_ordinal": None,
            "error_type": "TimeoutError",
            "error_message": "timed out",
        }
        with self.assertRaises(InvalidRunRecord):
            validate_run(run)

        run = _completed_run()
        run["cases"].append(dict(run["cases"][0], ordinal=2))
        run["dataset"]["case_count"] = 2
        run["aggregates"] = compute_aggregates(run["cases"])
        with self.assertRaises(InvalidRunRecord):
            validate_run(run)

        short = _completed_run()
        short["cases"] = short["cases"][:6]
        short["dataset"]["case_count"] = 6
        short["aggregates"] = compute_aggregates(short["cases"])
        with self.assertRaises(InvalidRunRecord):
            validate_run(short)

        boolean_ordinal = _completed_run()
        boolean_ordinal["cases"][1]["ordinal"] = True
        with self.assertRaises(InvalidRunRecord):
            validate_run(boolean_ordinal)

        boolean_failure = _shell(
            _plan([_case(0, "agent_failed", [])]),
            status="failed",
            remaining_only=False,
            stage1=_stage1_header(),
            failure={
                "phase": "agent",
                "case_ordinal": True,
                "error_type": "RuntimeError",
                "error_message": "catalog unavailable",
            },
        )
        with self.assertRaises(InvalidRunRecord):
            validate_run(boolean_failure)

        with self.assertRaises(RunNotFound):
            get_run(valid, self.root)

    def test_existing_run_is_not_overwritten(self):
        run = _completed_run()
        path = save_run(run, self.root)
        before = path.read_bytes()
        with self.assertRaises(RunAlreadyExists):
            save_run(run, self.root)
        self.assertEqual(path.read_bytes(), before)

    def test_partial_and_failed_runs_keep_sealed_evidence(self):
        sealed = _case(
            0,
            "agent_completed",
            [],
            evidence=[_evidence(content="book 23", status="success", outcome="returned")],
        )
        failed = _case(1, "agent_failed", [])
        partial = _shell(
            _plan([sealed, failed]),
            status="partial",
            remaining_only=False,
            stage1=_stage1_header("rejected"),
            failure={
                "phase": "agent",
                "case_ordinal": 1,
                "error_type": "RuntimeError",
                "error_message": "catalog unavailable",
            },
        )
        save_run(partial, self.root)
        loaded = get_run(partial["run_id"], self.root)
        self.assertEqual(loaded["status"], "partial")
        self.assertEqual(len(loaded["cases"]), PLANNED_CASES)
        self.assertEqual(
            [case["case_status"] for case in loaded["cases"]],
            ["agent_completed", "agent_failed"] + ["not_run"] * 5,
        )
        self.assertEqual(loaded["cases"][0]["tool_evidence"][0]["content"], "book 23")
        self.assertIsNone(loaded["cases"][2]["answer"])
        self.assertEqual(loaded["cases"][2]["stage2_metrics"], [])

        failed_run = _shell(
            _plan([_case(0, "agent_failed", [])]),
            status="failed",
            remaining_only=False,
            stage1=_stage1_header(),
            failure={
                "phase": "agent",
                "case_ordinal": 0,
                "error_type": "RuntimeError",
                "error_message": "catalog unavailable",
            },
        )
        save_run(failed_run, self.root)
        failed_loaded = get_run(failed_run["run_id"], self.root)
        self.assertEqual(failed_loaded["status"], "failed")
        self.assertEqual(len(failed_loaded["cases"]), PLANNED_CASES)
        self.assertEqual(failed_loaded["cases"][0]["case_status"], "agent_failed")
        self.assertTrue(all(case["case_status"] == "not_run" for case in failed_loaded["cases"][1:]))

    def test_aggregates_keep_stages_separate_and_do_not_invent_scores(self):
        stage1 = [
            _metric(name, 0.8, 0.2 if name == "Task Completion" else 0.3)
            for name in STAGE1_METRIC_NAMES
        ]
        stage2 = [
            _metric(name, 0.8, 0.9 if name == "Task Completion" else 0.4)
            for name in list(STAGE1_METRIC_NAMES) + ["Answer Correctness [GEval]"]
        ]
        cases = [
            _case(ordinal, "completed", stage2, stage1=stage1, evidence=[_evidence()])
            for ordinal in range(PLANNED_CASES)
        ]
        run = _shell(
            cases,
            status="completed",
            remaining_only=False,
            stage1={
                "status": "attached",
                "source_sha256": PROMPT_SHA,
                "attached_ordinals": list(range(PLANNED_CASES)),
                "reason": None,
                "tool_alignment": "matched",
            },
            failure=None,
        )
        validate_run(run)
        stage1_row = next(row for row in run["aggregates"]["stage1"] if row["name"] == "Task Completion")
        stage2_row = next(row for row in run["aggregates"]["stage2"] if row["name"] == "Task Completion")
        self.assertEqual(stage1_row["scores"], [0.2] * PLANNED_CASES)
        self.assertEqual(stage2_row["scores"], [0.9] * PLANNED_CASES)
        self.assertNotEqual(stage1_row["scores"], stage2_row["scores"])

        scored = _case(
            0,
            "completed",
            [_metric("Tool Correctness", 0.9, 0.0, success=False)],
            evidence=[_evidence()],
        )
        missing = _case(
            1,
            "completed",
            [_metric("Tool Correctness", 0.9, None, success=False, error="judge exploded")],
            evidence=[_evidence()],
        )
        partial = _shell(
            _plan([scored, missing]),
            status="partial",
            remaining_only=True,
            stage1=_stage1_header(),
            failure={
                "phase": "judge",
                "case_ordinal": None,
                "error_type": "TimeoutError",
                "error_message": "judge stopped",
            },
        )
        row = partial["aggregates"]["stage2"][0]
        self.assertEqual(row["scores"], [0.0, None])
        self.assertEqual(row["fails"], 2)
        self.assertEqual(row["errors"], 1)
        self.assertEqual(row["not_scored"], 5)
        self.assertEqual(row["derived_mean"], 0.0)
        self.assertIsNone(row["scores"][1])
        self.assertEqual(partial["aggregates"]["stage1"], [])
        save_run(partial, self.root)

        only_missing = _case(
            0,
            "completed",
            [_metric("Tool Correctness", 0.9, None, success=False, error="judge exploded")],
            evidence=[_evidence()],
        )
        blank = _shell(
            _plan([only_missing]),
            status="partial",
            remaining_only=True,
            stage1=_stage1_header(),
            failure={
                "phase": "judge",
                "case_ordinal": None,
                "error_type": "TimeoutError",
                "error_message": "judge stopped",
            },
        )
        self.assertNotIn("derived_mean", blank["aggregates"]["stage2"][0])
        blank["aggregates"]["stage2"][0]["scores"] = [0]
        with self.assertRaises(InvalidRunRecord):
            validate_run(blank)

    def test_stage1_association_attaches_minimized_evidence_or_rejects(self):
        one = _association_plan(1)
        pair = _association_plan(2)
        payload = _export(["refund case 0", "refund case 1"], STARTED)
        attached = associate_stage1(payload, pair, _window())
        self.assertEqual(attached["status"], "attached")
        self.assertEqual(attached["source_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(attached["attached_ordinals"], [0, 1])
        self.assertEqual(attached["tool_alignment"], "matched")
        dumped = json.dumps(attached)
        self.assertNotIn(MARKER, dumped)
        self.assertNotIn("verboseLogs", dumped)
        self.assertNotIn("messages", dumped)
        span = attached["case_stage1"][0]["stage1_trace"]["llm_spans"][0]
        self.assertEqual(
            set(span),
            {
                "name",
                "model",
                "provider",
                "status",
                "start_time",
                "end_time",
                "input_token_count",
                "output_token_count",
            },
        )

        long_output = "y" * (CONTENT_LIMIT + 1)
        long_payload = _export(["refund case 0"], STARTED, output=long_output)
        long_result = associate_stage1(long_payload, one, _window())
        content = long_result["case_stage1"][0]["stage1_trace"]["tool_spans"][0]
        self.assertEqual(content["content"], "y" * CONTENT_PREFIX)
        self.assertTrue(content["truncated"])
        self.assertEqual(content["content_sha256"], hashlib.sha256(long_output.encode("utf-8")).hexdigest())

        edge = "2026-11-09T11:59:58+05:30"
        edge_payload = _export(["refund case 0"], edge)
        self.assertEqual(associate_stage1(edge_payload, one, _window())["status"], "attached")
        end_edge = _export(["refund case 0"], STARTED, end="2026-11-09T12:10:02+05:30")
        self.assertEqual(associate_stage1(end_edge, one, _window())["status"], "attached")
        early = _export(["refund case 0"], "2026-11-09T11:59:57+05:30")
        self.assertEqual(associate_stage1(early, one, _window())["reason"], "outside_window")
        late_end = _export(["refund case 0"], STARTED, end="2026-11-09T12:10:03+05:30")
        self.assertEqual(associate_stage1(late_end, one, _window())["reason"], "outside_window")
        reversed_times = _export(
            ["refund case 0"],
            "2026-11-09T12:05:00+05:30",
            end="2026-11-09T12:04:00+05:30",
        )
        self.assertEqual(
            associate_stage1(reversed_times, one, _window())["reason"],
            "invalid_timestamps",
        )

        stale = _export(["refund case 0"], "2026-11-04T17:49:53.845Z")
        rejected = associate_stage1(stale, one, _window())
        self.assertEqual(rejected["status"], "rejected")
        self.assertEqual(rejected["reason"], "outside_window")
        self.assertEqual(rejected["case_stage1"], [])
        self.assertEqual(rejected["source_sha256"], hashlib.sha256(stale).hexdigest())

        seven = list(STAGE1_METRIC_NAMES) + [
            "Argument Correctness",
            "Tool Correctness",
            "Answer Correctness [GEval]",
        ]
        seven_payload = _export(["refund case 0"], STARTED, metric_names=seven)
        seven_result = associate_stage1(seven_payload, one, _window())
        self.assertEqual(seven_result["reason"], "not_stage1")
        self.assertEqual(seven_result["case_stage1"], [])

        full = _export([f"refund case {ordinal}" for ordinal in range(PLANNED_CASES)], STARTED)
        self.assertEqual(associate_stage1(full, pair, _window())["reason"], "count_mismatch")
        mismatch = _export(["refund case 0", "other"], STARTED)
        self.assertEqual(associate_stage1(mismatch, pair, _window())["reason"], "input_mismatch:1")
        differ = _export(["refund case 0"], STARTED, tool_name="issue_refund_ticket")
        differ_result = associate_stage1(differ, one, _window())
        self.assertEqual(differ_result["status"], "attached")
        self.assertEqual(differ_result["tool_alignment"], "differ")

        self.assertEqual(associate_stage1("not-bytes", one, _window())["reason"], "not_bytes")

    def test_associated_stage1_can_be_saved_without_conversation_text(self):
        case = _case(0, "agent_completed", [], evidence=[_evidence()])
        planned = _plan([case])
        payload = _export([case["input"]], STARTED)
        associated = associate_stage1(payload, planned, _window())
        case["stage1_metrics"] = associated["case_stage1"][0]["stage1_metrics"]
        case["stage1_trace"] = associated["case_stage1"][0]["stage1_trace"]
        run = _shell(
            planned,
            status="partial",
            remaining_only=False,
            stage1={
                "status": "attached",
                "source_sha256": associated["source_sha256"],
                "attached_ordinals": associated["attached_ordinals"],
                "reason": None,
                "tool_alignment": associated["tool_alignment"],
            },
            failure={
                "phase": "judge",
                "case_ordinal": None,
                "error_type": "TimeoutError",
                "error_message": "judge stopped",
            },
        )
        save_run(run, self.root)
        loaded = get_run(run["run_id"], self.root)
        self.assertEqual(loaded["stage1"]["status"], "attached")
        self.assertEqual(loaded["aggregates"]["stage1"][0]["scores"], [0.25])
        self.assertEqual(loaded["aggregates"]["stage2"], [])
        self.assertNotIn(MARKER, json.dumps(loaded))

    def test_tool_content_is_truncated_and_the_caller_dict_is_unchanged(self):
        text = "x" * (CONTENT_LIMIT + 25)
        verdict = _metric("Tool Correctness", 0.9, 1.0)
        case = _case(0, "completed", [verdict], evidence=[_evidence(text, "success", "returned")])
        case["tool_evidence"][0]["result_observed"] = True
        case["tool_evidence"][0]["matched"] = True
        others = [
            _case(ordinal, "completed", [verdict], evidence=[_evidence()])
            for ordinal in range(1, PLANNED_CASES)
        ]
        run = _shell(
            [case, *others],
            status="completed",
            remaining_only=True,
            stage1=_stage1_header(),
            failure=None,
        )
        save_run(run, self.root)
        self.assertEqual(run["cases"][0]["tool_evidence"][0]["content"], text)
        stored = get_run(run["run_id"], self.root)["cases"][0]["tool_evidence"][0]
        self.assertEqual(stored["content"], "x" * CONTENT_PREFIX)
        self.assertTrue(stored["truncated"])
        self.assertEqual(stored["content_sha256"], hashlib.sha256(text.encode("utf-8")).hexdigest())

        exact = _evidence("z" * CONTENT_LIMIT, "success", "returned")
        exact["result_observed"] = True
        exact["matched"] = True
        exact_case = _case(0, "completed", [verdict], evidence=[exact])
        exact_run = _shell(
            [exact_case, *others],
            status="completed",
            remaining_only=True,
            stage1=_stage1_header(),
            failure=None,
        )
        save_run(exact_run, self.root)
        stored_exact = get_run(exact_run["run_id"], self.root)["cases"][0]["tool_evidence"][0]
        self.assertEqual(len(stored_exact["content"]), CONTENT_LIMIT)
        self.assertNotIn("truncated", stored_exact)

        wide = {"b": 1, "a": "y" * CONTENT_LIMIT}
        wide_evidence = _evidence(wide, "success", "returned")
        wide_evidence["result_observed"] = True
        wide_evidence["matched"] = True
        wide_case = _case(0, "completed", [verdict], evidence=[wide_evidence])
        wide_run = _shell(
            [wide_case, *others],
            status="completed",
            remaining_only=True,
            stage1=_stage1_header(),
            failure=None,
        )
        save_run(wide_run, self.root)
        self.assertIs(wide_run["cases"][0]["tool_evidence"][0]["content"], wide)
        wide_text = _canonical(wide)
        stored_wide = get_run(wide_run["run_id"], self.root)["cases"][0]["tool_evidence"][0]
        self.assertGreater(len(wide_text), CONTENT_LIMIT)
        self.assertEqual(stored_wide["content"], wide_text[:CONTENT_PREFIX])
        self.assertTrue(stored_wide["truncated"])
        self.assertEqual(
            stored_wide["content_sha256"],
            hashlib.sha256(wide_text.encode("utf-8")).hexdigest(),
        )
        self.assertTrue(stored_wide["content"].startswith('{"a":'))

        tall = ["q" * (CONTENT_LIMIT + 8)]
        span_metrics = [_metric(name, 0.8, 0.25) for name in STAGE1_METRIC_NAMES]
        span_case = _case(0, "agent_completed", [], stage1=span_metrics, evidence=[_evidence()])
        span_case["stage1_trace"]["tool_spans"][0]["content"] = tall
        span_run = _shell(
            _plan([span_case]),
            status="partial",
            remaining_only=False,
            stage1={
                "status": "attached",
                "source_sha256": PROMPT_SHA,
                "attached_ordinals": [0],
                "reason": None,
                "tool_alignment": "matched",
            },
            failure={
                "phase": "judge",
                "case_ordinal": None,
                "error_type": "TimeoutError",
                "error_message": "judge stopped",
            },
        )
        save_run(span_run, self.root)
        self.assertIs(span_case["stage1_trace"]["tool_spans"][0]["content"], tall)
        tall_text = _canonical(tall)
        stored_span = get_run(span_run["run_id"], self.root)["cases"][0]["stage1_trace"]["tool_spans"][0]
        self.assertEqual(stored_span["content"], tall_text[:CONTENT_PREFIX])
        self.assertTrue(stored_span["truncated"])
        self.assertEqual(
            stored_span["content_sha256"],
            hashlib.sha256(tall_text.encode("utf-8")).hexdigest(),
        )

        listed = _export(["refund case 0"], STARTED, output=tall)
        listed_span = associate_stage1(listed, _association_plan(1), _window())
        associated_span = listed_span["case_stage1"][0]["stage1_trace"]["tool_spans"][0]
        self.assertEqual(associated_span["content"], tall_text[:CONTENT_PREFIX])
        self.assertEqual(associated_span["content_sha256"], hashlib.sha256(tall_text.encode("utf-8")).hexdigest())

    def test_missing_corrupt_and_inconsistent_indexes_are_rebuilt(self):
        run = _completed_run()
        save_run(run, self.root)
        index = self.root / "index.json"
        index.unlink()
        self.assertEqual(list_runs(self.root)[0]["run_id"], run["run_id"])
        self.assertTrue(index.is_file())

        index.write_text("{", encoding="utf-8")
        self.assertEqual(list_runs(self.root)[0]["run_id"], run["run_id"])
        quarantined = list(self.root.glob("index.corrupt-*.json"))
        self.assertEqual(len(quarantined), 1)
        self.assertEqual(json.loads(index.read_text(encoding="utf-8"))["runs"][0]["status"], "completed")

        loaded_index = json.loads(index.read_text(encoding="utf-8"))
        loaded_index["runs"][0]["status"] = "failed"
        loaded_index["runs"].append(dict(loaded_index["runs"][0], run_id=new_run_id()))
        index.write_text(json.dumps(loaded_index), encoding="utf-8")
        self.assertEqual(list_runs(self.root)[0]["status"], "completed")
        self.assertEqual(len(list_runs(self.root)), 1)

        (self.root / "not-a-run.json").write_text("{}", encoding="utf-8")
        list_runs(self.root)
        rebuilt = json.loads(index.read_text(encoding="utf-8"))
        self.assertEqual(rebuilt["unreadable"], ["not-a-run.json"])
        self.assertEqual(rebuilt["runs"][0]["run_id"], run["run_id"])

        broken_id = new_run_id()
        (self.root / f"{broken_id}.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(InvalidRunRecord):
            get_run(broken_id, self.root)
        self.assertNotIn(broken_id, [item["run_id"] for item in list_runs(self.root)])

    def test_temporary_files_and_failed_replacements_do_not_damage_stored_runs(self):
        run = _completed_run()
        path = save_run(run, self.root)
        temporary = Path(str(path) + ".tmp")
        temporary.write_text('{"status": "failed"}', encoding="utf-8")
        self.assertEqual(get_run(run["run_id"], self.root)["status"], "completed")

        real_replace = os.replace

        def fail_run_replace(src, dst):
            if Path(dst).name != "index.json":
                raise OSError("disk")
            return real_replace(src, dst)

        second = _completed_run()
        with patch("run_store.os.replace", side_effect=fail_run_replace):
            with self.assertRaises(OSError):
                save_run(second, self.root)
        with self.assertRaises(RunNotFound):
            get_run(second["run_id"], self.root)
        self.assertEqual(list_runs(self.root)[0]["run_id"], run["run_id"])

        def fail_index_replace(src, dst):
            if Path(dst).name == "index.json":
                raise OSError("index")
            return real_replace(src, dst)

        third = _completed_run()
        with patch("run_store.os.replace", side_effect=fail_index_replace):
            with self.assertRaises(OSError):
                save_run(third, self.root)
        self.assertEqual(get_run(third["run_id"], self.root)["run_id"], third["run_id"])
        listed = [item["run_id"] for item in list_runs(self.root)]
        self.assertIn(third["run_id"], listed)
        self.assertIn(run["run_id"], listed)

    def test_token_counts_keep_whole_numbers_and_reject_other_values(self):
        self.assertIsNone(_normalize_token_count(None, "input_token_count"))
        self.assertIsNone(_normalize_token_count(None, "output_token_count"))
        for label in ("input_token_count", "output_token_count"):
            preserved = _normalize_token_count(10, label)
            self.assertEqual(preserved, 10)
            self.assertIs(type(preserved), int)
            converted = _normalize_token_count(760.0, label)
            self.assertEqual(converted, 760)
            self.assertIs(type(converted), int)
            for value in (
                760.5,
                True,
                False,
                float("nan"),
                float("inf"),
                float("-inf"),
                "760",
                -1,
                -1.0,
            ):
                with self.subTest(label=label, value=value):
                    with self.assertRaises(InvalidRunRecord):
                        _normalize_token_count(value, label)

        one = _association_plan(1)
        payload = _export(
            ["refund case 0"],
            STARTED,
            input_tokens=760.0,
            output_tokens=100.0,
        )
        attached = associate_stage1(payload, one, _window())
        span = attached["case_stage1"][0]["stage1_trace"]["llm_spans"][0]
        self.assertEqual(span["input_token_count"], 760)
        self.assertIs(type(span["input_token_count"]), int)
        self.assertEqual(span["output_token_count"], 100)
        self.assertIs(type(span["output_token_count"]), int)
        case = _case(0, "agent_completed", [], evidence=[_evidence()])
        planned = _plan([case])
        case["stage1_metrics"] = attached["case_stage1"][0]["stage1_metrics"]
        case["stage1_trace"] = attached["case_stage1"][0]["stage1_trace"]
        run = _shell(
            planned,
            status="partial",
            remaining_only=False,
            stage1={
                "status": "attached",
                "source_sha256": attached["source_sha256"],
                "attached_ordinals": attached["attached_ordinals"],
                "reason": None,
                "tool_alignment": attached["tool_alignment"],
            },
            failure={
                "phase": "judge",
                "case_ordinal": None,
                "error_type": "RateLimitError",
                "error_message": "judge stopped",
            },
        )
        save_run(run, self.root)
        loaded = get_run(run["run_id"], self.root)
        loaded_span = loaded["cases"][0]["stage1_trace"]["llm_spans"][0]
        self.assertEqual(loaded_span["input_token_count"], 760)
        self.assertIs(type(loaded_span["input_token_count"]), int)
        self.assertEqual(loaded_span["output_token_count"], 100)
        self.assertIs(type(loaded_span["output_token_count"]), int)

        absent = _export(
            ["refund case 0"],
            STARTED,
            input_tokens=None,
            output_tokens=None,
        )
        absent_span = associate_stage1(absent, one, _window())["case_stage1"][0]["stage1_trace"]["llm_spans"][0]
        self.assertIsNone(absent_span["input_token_count"])
        self.assertIsNone(absent_span["output_token_count"])

        for field, value in (
            ("input_tokens", 760.5),
            ("output_tokens", 760.5),
            ("input_tokens", True),
            ("output_tokens", False),
            ("input_tokens", float("nan")),
            ("output_tokens", float("inf")),
            ("input_tokens", float("-inf")),
            ("output_tokens", "760"),
        ):
            with self.subTest(boundary=field, value=value):
                kwargs = {"input_tokens": 10, "output_tokens": 4, field: value}
                with self.assertRaises(InvalidRunRecord):
                    associate_stage1(
                        _export(["refund case 0"], STARTED, **kwargs),
                        one,
                        _window(),
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
