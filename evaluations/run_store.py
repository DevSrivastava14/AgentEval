"""Persist AgentEval runs as JSON files.

This module does not call the refund agent, DeepEval, or a model. It stores
records the caller has already built. Stage-1 and stage-2 verdicts stay in
separate lists. A missing score stays missing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

if __package__:
    from .profiles import PROFILE_RECORD_IDS
    from .trace_evidence import OUTCOMES
else:
    from profiles import PROFILE_RECORD_IDS
    from trace_evidence import OUTCOMES

SCHEMA_VERSION = "agenteval-run-v1"
INDEX_VERSION = "agenteval-run-index-v1"
DATASET_ID = "original-seven-goldens"
V1_DATASET_ID = "agenteval-dataset-v1"
V1_DATASET_VERSION = "agenteval-dataset-v1"
CONTENT_LIMIT = 16384
CONTENT_PREFIX = 512
PLANNED_CASES = 7
V1_REFERENCE_DATE = "2026-11-04"
DATASET_PLANS = {
    DATASET_ID: {
        "version": None,
        "case_count": PLANNED_CASES,
        "dataset_v1_used": False,
        "reference_date": None,
    },
    V1_DATASET_ID: {
        "version": V1_DATASET_VERSION,
        "case_count": 26,
        "dataset_v1_used": True,
        "reference_date": V1_REFERENCE_DATE,
    },
}
WINDOW_SLACK = timedelta(seconds=2)

STAGE1_METRIC_NAMES = (
    "Task Completion",
    "Step Efficiency",
    "Plan Quality",
    "Plan Adherence",
)
STAGE2_METRIC_NAMES = (
    "Argument Correctness",
    "Tool Correctness",
    "Answer Correctness [GEval]",
)
KNOWN_METRICS = STAGE1_METRIC_NAMES + STAGE2_METRIC_NAMES
SEALED_STATUSES = frozenset({"agent_completed", "judge_failed", "completed"})
CASE_STATUSES = frozenset(
    {"not_run", "agent_failed", "agent_completed", "judge_failed", "completed"}
)
RUN_STATUSES = frozenset({"completed", "partial", "failed"})
FAILURE_PHASES = frozenset({"agent", "stage1_capture", "judge", "persist"})
STAGE1_STATUSES = frozenset({"attached", "rejected", "not_applicable"})

RUN_ID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
CLOCK_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

TOP_LEVEL_FIELDS = frozenset(
    {
        "schema_version",
        "run_id",
        "created_at",
        "status",
        "failure",
        "runner",
        "agent_clock_date",
        "dataset",
        "agent",
        "answer_formatter",
        "judge",
        "prompt",
        "configuration",
        "timing",
        "stage1",
        "cases",
        "aggregates",
    }
)
CASE_FIELDS = frozenset(
    {
        "ordinal",
        "record_id",
        "case_status",
        "input",
        "expected_output",
        "expected_tools",
        "thread_id",
        "answer",
        "conversation",
        "error",
        "tool_evidence",
        "stage2_tools_called",
        "stage1_metrics",
        "stage2_metrics",
        "stage1_trace",
    }
)
EVIDENCE_FIELDS = frozenset(
    {
        "order",
        "name",
        "tool_call_id",
        "arguments",
        "content",
        "status",
        "outcome",
        "result_name",
        "result_observed",
        "matched",
    }
)
METRIC_FIELDS = frozenset(
    {
        "name",
        "threshold",
        "success",
        "score",
        "reason",
        "evaluation_model",
        "error",
    }
)
TRACE_FIELDS = frozenset(
    {"uuid", "status", "start_time", "end_time", "llm_spans", "tool_spans"}
)
LLM_SPAN_FIELDS = frozenset(
    {
        "name",
        "model",
        "provider",
        "status",
        "start_time",
        "end_time",
        "input_token_count",
        "output_token_count",
    }
)
TOOL_SPAN_FIELDS = frozenset(
    {"name", "status", "start_time", "end_time", "arguments", "content"}
)
SUMMARY_FIELDS = frozenset(
    {
        "run_id",
        "created_at",
        "status",
        "dataset_id",
        "case_count",
        "sealed_cases",
        "schema_version",
    }
)


class RunStoreError(Exception):
    """The run store could not validate, read, or write a record."""


class InvalidRunId(RunStoreError):
    """The run id is not a canonical UUID version 4."""


class UnsupportedSchema(RunStoreError):
    """The record's schema version is not agenteval-run-v1."""


class InvalidRunRecord(RunStoreError):
    """The record is missing a field, has the wrong type, or disagrees with itself."""


class RunNotFound(RunStoreError):
    """No run file exists for this id."""


class RunAlreadyExists(RunStoreError):
    """A run file with this id is already stored."""


def new_run_id() -> str:
    """Return a canonical lowercase UUID version 4."""
    return str(uuid.uuid4())


def validate_run(run: dict) -> dict:
    """Raise unless `run` matches agenteval-run-v1. Return the same dictionary."""
    if not isinstance(run, dict):
        raise InvalidRunRecord("run must be an object")
    allowed = set(TOP_LEVEL_FIELDS)
    if "profile" in run:
        allowed.add("profile")
    _exact_keys(run, allowed, "run")
    if run["schema_version"] != SCHEMA_VERSION:
        raise UnsupportedSchema(
            f"schema_version must be {SCHEMA_VERSION!r}, got {run['schema_version']!r}"
        )
    _validate_run_id(run["run_id"])
    _require_timestamp(run["created_at"], "created_at")
    if run["status"] not in RUN_STATUSES:
        raise InvalidRunRecord(f"status is invalid: {run['status']!r}")
    _validate_failure(run)
    _validate_runner(run["runner"])
    _validate_clock(run["agent_clock_date"])
    _validate_dataset(run["dataset"])
    reference = run["dataset"]["reference_date"]
    if reference is not None and run["agent_clock_date"] != reference:
        raise InvalidRunRecord(
            "agent_clock_date must equal the dataset reference date"
        )
    _validate_agent(run["agent"])
    _validate_formatter(run["answer_formatter"])
    _validate_judge(run["judge"])
    _validate_prompt(run["prompt"])
    config_metrics = _validate_configuration(run["configuration"])
    _validate_timing(run["timing"])
    if _contains_key(run, "reasoning_content"):
        raise InvalidRunRecord("reasoning_content is not stored")
    if "profile" in run:
        if run["dataset"]["id"] != V1_DATASET_ID:
            raise InvalidRunRecord("profile is valid only for agenteval-dataset-v1")
        _validate_profile_object(run["profile"])
        stored_count = run["profile"]["expected_count"]
    else:
        stored_count = run["dataset"]["case_count"]
    cases = _validate_cases(
        run["cases"],
        config_metrics,
        run["dataset"]["id"],
        stored_count,
    )
    _validate_stage1_header(run["stage1"], run["runner"], cases)
    _validate_case_stage_payloads(run["stage1"], cases)
    _status_rules(run, cases)
    expected = compute_aggregates(cases)
    if run["aggregates"] != expected:
        raise InvalidRunRecord("aggregates do not match the case verdicts")
    if "profile" in run:
        _validate_profile_cases(run["profile"], cases)
    elif run["dataset"]["case_count"] != len(cases):
        raise InvalidRunRecord("dataset.case_count must equal the number of cases")
    return run


def compute_aggregates(cases: list[dict]) -> dict:
    """Count copied verdicts. Missing verdicts are not_scored and are not zeroes."""
    if not isinstance(cases, list):
        raise InvalidRunRecord("cases must be a list")
    return {
        "stage1": _aggregate_side(cases, "stage1_metrics", STAGE1_METRIC_NAMES),
        "stage2": _aggregate_side(cases, "stage2_metrics", KNOWN_METRICS),
    }


def associate_stage1(export_bytes: bytes, cases: list[dict], window: dict) -> dict:
    """Bind a DeepEval stage-1 export to these cases, or reject it.

    Rejection is a result. It does not raise. The returned trace omits
    conversation text and model reasoning.
    """
    if not isinstance(cases, list) or not isinstance(window, dict):
        raise InvalidRunRecord("cases and window are required")
    opened, closed = _window_bounds(window)
    if not isinstance(export_bytes, bytes):
        return _rejection(None, "not_bytes")
    digest = hashlib.sha256(export_bytes).hexdigest()
    try:
        export = json.loads(export_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _rejection(digest, "not_json")
    exported = export.get("testCases") if isinstance(export, dict) else None
    if not isinstance(exported, list):
        return _rejection(digest, "missing_test_cases")
    minimized: list[dict] = []
    for index, item in enumerate(exported):
        if not isinstance(item, dict):
            return _rejection(digest, "missing_trace")
        metrics = _stage1_metrics(item.get("metricsData"))
        if metrics is None:
            return _rejection(digest, "not_stage1")
        trace = _minimize_trace(item.get("trace"))
        if trace is None:
            return _rejection(digest, "missing_trace")
        start = _parse_timestamp(trace["start_time"], f"export case {index} start_time")
        end = _parse_timestamp(trace["end_time"], f"export case {index} end_time")
        if end < start:
            return _rejection(digest, "invalid_timestamps")
        if start < opened or start > closed or end < opened or end > closed:
            return _rejection(digest, "outside_window")
        minimized.append(
            {
                "input": item.get("input"),
                "tools": _export_tool_names(item.get("toolsCalled")),
                "stage1_metrics": metrics,
                "stage1_trace": trace,
            }
        )
    selected = _select_cases(cases, len(minimized))
    if selected is None:
        return _rejection(digest, "count_mismatch")
    for offset, case in enumerate(selected):
        if minimized[offset]["input"] != case.get("input"):
            return _rejection(digest, f"input_mismatch:{case.get('ordinal')}")
    alignment = "matched"
    attached: list[dict] = []
    for offset, case in enumerate(selected):
        evidence_names = _evidence_names(case.get("tool_evidence"))
        if evidence_names != minimized[offset]["tools"]:
            alignment = "differ"
        attached.append(
            {
                "ordinal": case.get("ordinal"),
                "stage1_metrics": minimized[offset]["stage1_metrics"],
                "stage1_trace": minimized[offset]["stage1_trace"],
            }
        )
    return {
        "status": "attached",
        "source_sha256": digest,
        "attached_ordinals": [item["ordinal"] for item in attached],
        "reason": None,
        "tool_alignment": alignment,
        "case_stage1": attached,
    }


def save_run(run: dict, root: Path | str) -> Path:
    """Validate and atomically write one new run, then refresh the index."""
    if not isinstance(run, dict) or "run_id" not in run:
        raise InvalidRunRecord("run must be an object with run_id")
    _validate_run_id(run["run_id"])
    directory = _directory(root, create=True)
    destination = _run_path(directory, run["run_id"])
    if destination.exists():
        raise RunAlreadyExists(f"run already exists: {run['run_id']}")
    stored = _json_copy(run)
    _truncate_run(stored)
    validate_run(stored)
    _atomic_write(destination, _dump(stored))
    _ensure_index(directory)
    return destination


def get_run(run_id: str, root: Path | str) -> dict:
    """Return one validated run file. The index is not consulted."""
    directory = _directory(root, create=False)
    path = _run_path(directory, run_id)
    if not path.is_file():
        raise RunNotFound(f"run not found: {run_id}")
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InvalidRunRecord(f"run file is not valid JSON: {path.name}") from exc
    return validate_run(loaded)


def list_runs(root: Path | str) -> list[dict]:
    """Return index summaries, newest first. Repair the index when it disagrees."""
    directory = _directory(root, create=False)
    if not directory.exists():
        return []
    index = _ensure_index(directory)
    return list(index["runs"])


def _aggregate_side(cases: list[dict], field: str, order: tuple[str, ...]) -> list[dict]:
    rows = []
    for name in order:
        verdicts = []
        for case in cases:
            metrics = case.get(field)
            if not isinstance(metrics, list):
                raise InvalidRunRecord(f"{field} must be a list")
            matches = [item for item in metrics if isinstance(item, dict) and item.get("name") == name]
            if len(matches) > 1:
                raise InvalidRunRecord(f"duplicate metric {name!r}")
            if matches:
                verdicts.append(matches[0])
        if not verdicts:
            continue
        threshold = verdicts[0].get("threshold")
        scores = []
        passes = fails = errors = 0
        numeric: list[float] = []
        for verdict in verdicts:
            if verdict.get("threshold") != threshold:
                raise InvalidRunRecord(f"threshold for {name!r} is inconsistent")
            score = verdict.get("score")
            scores.append(score)
            if isinstance(score, (int, float)) and not isinstance(score, bool):
                numeric.append(float(score))
            success = verdict.get("success")
            if success is True:
                passes += 1
            elif success is False:
                fails += 1
            error = verdict.get("error")
            if isinstance(error, str) and error:
                errors += 1
        row = {
            "name": name,
            "threshold": threshold,
            "scores": scores,
            "passes": passes,
            "fails": fails,
            "errors": errors,
            "not_scored": len(cases) - len(verdicts),
        }
        if numeric:
            row["derived_mean"] = sum(numeric) / len(numeric)
        rows.append(row)
    return rows


def _validate_failure(run: dict) -> None:
    failure = run["failure"]
    status = run["status"]
    if status == "completed":
        if failure is not None:
            raise InvalidRunRecord("a completed run has no failure")
        return
    if not isinstance(failure, dict):
        raise InvalidRunRecord("partial and failed runs require failure")
    _exact_keys(failure, {"phase", "case_ordinal", "error_type", "error_message"}, "failure")
    if failure["phase"] not in FAILURE_PHASES:
        raise InvalidRunRecord(f"failure.phase is invalid: {failure['phase']!r}")
    ordinal = failure["case_ordinal"]
    if ordinal is not None and not _is_strict_int(ordinal):
        raise InvalidRunRecord("failure.case_ordinal must be an integer or null")
    if not isinstance(failure["error_type"], str) or not failure["error_type"]:
        raise InvalidRunRecord("failure.error_type is required")
    if not isinstance(failure["error_message"], str) or not failure["error_message"]:
        raise InvalidRunRecord("failure.error_message is required")


def _validate_runner(runner: object) -> None:
    if not isinstance(runner, dict):
        raise InvalidRunRecord("runner must be an object")
    _exact_keys(runner, {"entrypoint", "remaining_only"}, "runner")
    if not isinstance(runner["entrypoint"], str) or not runner["entrypoint"]:
        raise InvalidRunRecord("runner.entrypoint is required")
    if not isinstance(runner["remaining_only"], bool):
        raise InvalidRunRecord("runner.remaining_only must be a boolean")


def _validate_clock(value: object) -> None:
    if not isinstance(value, str) or CLOCK_RE.fullmatch(value) is None:
        raise InvalidRunRecord("agent_clock_date must be YYYY-MM-DD")
    datetime.strptime(value, "%Y-%m-%d")


def _validate_dataset(dataset: object) -> None:
    if not isinstance(dataset, dict):
        raise InvalidRunRecord("dataset must be an object")
    _exact_keys(
        dataset,
        {"id", "version", "case_count", "dataset_v1_used", "reference_date"},
        "dataset",
    )
    plan = DATASET_PLANS.get(dataset["id"])
    if plan is None:
        raise InvalidRunRecord(f"dataset.id is not a known dataset: {dataset['id']!r}")
    if dataset["version"] != plan["version"]:
        raise InvalidRunRecord("dataset.version does not match the dataset id")
    if dataset["dataset_v1_used"] is not plan["dataset_v1_used"]:
        raise InvalidRunRecord("dataset.dataset_v1_used does not match the dataset id")
    if not _is_strict_int(dataset["case_count"]):
        raise InvalidRunRecord("dataset.case_count must be an integer")
    if dataset["case_count"] != plan["case_count"]:
        raise InvalidRunRecord(
            f"{dataset['id']} plans exactly {plan['case_count']} cases"
        )
    if dataset["reference_date"] != plan["reference_date"]:
        raise InvalidRunRecord("dataset.reference_date does not match the dataset id")


def _validate_agent(agent: object) -> None:
    if not isinstance(agent, dict):
        raise InvalidRunRecord("agent must be an object")
    _exact_keys(agent, {"provider", "model", "temperature"}, "agent")
    _nonempty(agent["provider"], "agent.provider")
    _nonempty(agent["model"], "agent.model")
    _number(agent["temperature"], "agent.temperature")


def _validate_formatter(formatter: object) -> None:
    if not isinstance(formatter, dict):
        raise InvalidRunRecord("answer_formatter must be an object")
    _exact_keys(formatter, {"provider", "model", "response_format"}, "answer_formatter")
    _nonempty(formatter["provider"], "answer_formatter.provider")
    _nonempty(formatter["model"], "answer_formatter.model")
    _nonempty(formatter["response_format"], "answer_formatter.response_format")


def _validate_judge(judge: object) -> None:
    if not isinstance(judge, dict):
        raise InvalidRunRecord("judge must be an object")
    _exact_keys(
        judge,
        {"provider", "model", "temperature", "max_tokens", "timeout_seconds", "max_retries"},
        "judge",
    )
    _nonempty(judge["provider"], "judge.provider")
    _nonempty(judge["model"], "judge.model")
    _number(judge["temperature"], "judge.temperature")
    _whole(judge["max_tokens"], "judge.max_tokens")
    _number(judge["timeout_seconds"], "judge.timeout_seconds")
    _whole(judge["max_retries"], "judge.max_retries")


def _validate_prompt(prompt: object) -> None:
    if not isinstance(prompt, dict):
        raise InvalidRunRecord("prompt must be an object")
    _exact_keys(prompt, {"version", "sha256"}, "prompt")
    if prompt["version"] is not None:
        raise InvalidRunRecord("prompt.version must be null")
    if not isinstance(prompt["sha256"], str) or SHA256_RE.fullmatch(prompt["sha256"]) is None:
        raise InvalidRunRecord("prompt.sha256 must be a hex digest")


def _validate_configuration(configuration: object) -> list[dict]:
    if not isinstance(configuration, dict):
        raise InvalidRunRecord("configuration must be an object")
    _exact_keys(
        configuration,
        {"use_cache", "write_cache", "run_async", "inspect_after_run", "metrics"},
        "configuration",
    )
    for flag in ("use_cache", "write_cache", "run_async", "inspect_after_run"):
        if not isinstance(configuration[flag], bool):
            raise InvalidRunRecord(f"configuration.{flag} must be a boolean")
    metrics = configuration["metrics"]
    if not isinstance(metrics, list) or not metrics:
        raise InvalidRunRecord("configuration.metrics must be a non-empty list")
    seen: set[str] = set()
    for index, metric in enumerate(metrics):
        if not isinstance(metric, dict):
            raise InvalidRunRecord(f"configuration.metrics[{index}] must be an object")
        allowed = {"name", "threshold", "evaluation_params", "evaluation_steps"}
        _exact_keys(metric, allowed, f"configuration.metrics[{index}]", allow_subset=True)
        if "name" not in metric or "threshold" not in metric:
            raise InvalidRunRecord(f"configuration.metrics[{index}] needs name and threshold")
        if metric["name"] not in KNOWN_METRICS:
            raise InvalidRunRecord(f"unknown metric {metric['name']!r}")
        if metric["name"] in seen:
            raise InvalidRunRecord(f"duplicate configuration metric {metric['name']!r}")
        seen.add(metric["name"])
        _number(metric["threshold"], f"{metric['name']} threshold")
        if "evaluation_params" in metric:
            _string_list(metric["evaluation_params"], "evaluation_params")
        if "evaluation_steps" in metric:
            _string_list(metric["evaluation_steps"], "evaluation_steps")
    return metrics


def _validate_timing(timing: object) -> None:
    if not isinstance(timing, dict):
        raise InvalidRunRecord("timing must be an object")
    _exact_keys(
        timing,
        {"started_at", "finished_at", "agent_seconds", "judge_seconds", "total_seconds"},
        "timing",
    )
    started = _require_timestamp(timing["started_at"], "timing.started_at")
    finished = _require_timestamp(timing["finished_at"], "timing.finished_at")
    if finished < started:
        raise InvalidRunRecord("timing.finished_at is earlier than started_at")
    for field in ("agent_seconds", "judge_seconds", "total_seconds"):
        value = timing[field]
        if value is not None:
            _number(value, f"timing.{field}")


def _validate_profile_object(profile: object) -> None:
    if not isinstance(profile, dict):
        raise InvalidRunRecord("profile must be an object")
    _exact_keys(
        profile,
        {"name", "selected_record_ids", "expected_count", "completed_count"},
        "profile",
    )
    name = profile["name"]
    if name not in PROFILE_RECORD_IDS:
        raise InvalidRunRecord(f"unknown profile {name!r}")
    selected = profile["selected_record_ids"]
    if not isinstance(selected, list) or any(not isinstance(item, str) or not item for item in selected):
        raise InvalidRunRecord("profile.selected_record_ids must be non-empty strings")
    canonical = list(PROFILE_RECORD_IDS[name])
    if selected != canonical:
        raise InvalidRunRecord(f"profile selected_record_ids do not match {name}")
    if not _is_strict_int(profile["expected_count"]):
        raise InvalidRunRecord("profile.expected_count must be an integer")
    if profile["expected_count"] != len(canonical):
        raise InvalidRunRecord("profile.expected_count must equal the selected record ids")
    if not _is_strict_int(profile["completed_count"]):
        raise InvalidRunRecord("profile.completed_count must be an integer")
    if profile["completed_count"] < 0 or profile["completed_count"] > profile["expected_count"]:
        raise InvalidRunRecord("profile.completed_count is outside the selected cases")


def _validate_profile_cases(profile: dict, cases: list[dict]) -> None:
    if len(cases) != profile["expected_count"]:
        raise InvalidRunRecord("profile.expected_count must equal the number of stored cases")
    actual = [case["record_id"] for case in cases]
    if actual != profile["selected_record_ids"]:
        raise InvalidRunRecord("stored record ids do not match the profile")
    completed = sum(case["case_status"] == "completed" for case in cases)
    if profile["completed_count"] != completed:
        raise InvalidRunRecord("profile.completed_count does not match completed cases")


def _validate_cases(
    cases: object,
    config_metrics: list[dict],
    dataset_id: str,
    case_count: int,
) -> list[dict]:
    if not isinstance(cases, list) or len(cases) != case_count:
        raise InvalidRunRecord(
            f"{dataset_id} plans exactly {case_count} cases"
        )
    config_names = [item["name"] for item in config_metrics]
    config_thresholds = {item["name"]: item["threshold"] for item in config_metrics}
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise InvalidRunRecord(f"case {index} must be an object")
        _exact_keys(case, CASE_FIELDS, f"case {index}")
        if not _is_strict_int(case["ordinal"]):
            raise InvalidRunRecord(f"case {index} ordinal must be an integer")
        if case["ordinal"] != index:
            raise InvalidRunRecord(f"case ordinal {case['ordinal']!r} is out of order")
        if case["case_status"] not in CASE_STATUSES:
            raise InvalidRunRecord(f"case_status is invalid: {case['case_status']!r}")
        _nonempty(case["input"], f"case {index} input")
        _nonempty(case["expected_output"], f"case {index} expected_output")
        _validate_expected_tools(case["expected_tools"], index)
        _validate_case_body(case, index, config_names, config_thresholds)
    _validate_record_identity(cases, dataset_id)
    return cases


def _validate_record_identity(cases: list[dict], dataset_id: str) -> None:
    seen: set[str] = set()
    for case in cases:
        record_id = case["record_id"]
        if dataset_id == DATASET_ID:
            if record_id is not None:
                raise InvalidRunRecord(
                    "original-seven cases have no dataset-v1 record id"
                )
            continue
        _nonempty(record_id, f"case {case['ordinal']} record_id")
        if record_id in seen:
            raise InvalidRunRecord(f"duplicate record id {record_id}")
        seen.add(record_id)


def _validate_case_body(
    case: dict,
    index: int,
    config_names: list[str],
    config_thresholds: dict[str, Any],
) -> None:
    status = case["case_status"]
    sealed = status in SEALED_STATUSES
    if sealed:
        if not isinstance(case["thread_id"], str) or not case["thread_id"]:
            raise InvalidRunRecord(f"case {index} thread_id is required")
        _nonempty(case["answer"], f"case {index} answer")
        if not isinstance(case["conversation"], bool):
            raise InvalidRunRecord(f"case {index} conversation must be a boolean")
        if not isinstance(case["tool_evidence"], list):
            raise InvalidRunRecord(f"case {index} tool_evidence must be a list")
        if not isinstance(case["stage2_tools_called"], list):
            raise InvalidRunRecord(f"case {index} stage2_tools_called must be a list")
    else:
        if case["thread_id"] is not None or case["answer"] is not None:
            raise InvalidRunRecord(f"case {index} has no answer to store")
        if case["conversation"] is not None or case["tool_evidence"] is not None:
            raise InvalidRunRecord(f"case {index} has no tool evidence to store")
        if case["stage2_tools_called"] is not None:
            raise InvalidRunRecord(f"case {index} has no stage-2 tool calls to store")
    if status in {"agent_failed", "judge_failed"}:
        _validate_error_object(case["error"], f"case {index} error")
    elif case["error"] is not None:
        raise InvalidRunRecord(f"case {index} error must be null")
    if isinstance(case["tool_evidence"], list):
        for evidence in case["tool_evidence"]:
            _validate_evidence(evidence, index)
    if isinstance(case["stage2_tools_called"], list):
        for call in case["stage2_tools_called"]:
            _validate_called_tool(call, index)
    _validate_metric_list(
        case["stage2_metrics"],
        index,
        "stage2_metrics",
        config_names,
        config_thresholds,
        exact=status == "completed",
        empty=status in {"not_run", "agent_failed", "agent_completed"},
    )
    _validate_metric_list(
        case["stage1_metrics"],
        index,
        "stage1_metrics",
        list(STAGE1_METRIC_NAMES),
        config_thresholds,
        exact=False,
        empty=False,
    )


def _validate_stage1_header(stage1: object, runner: dict, cases: list[dict]) -> None:
    if not isinstance(stage1, dict):
        raise InvalidRunRecord("stage1 must be an object")
    _exact_keys(
        stage1,
        {"status", "source_sha256", "attached_ordinals", "reason", "tool_alignment"},
        "stage1",
    )
    status = stage1["status"]
    if status not in STAGE1_STATUSES:
        raise InvalidRunRecord(f"stage1.status is invalid: {status!r}")
    ordinals = stage1["attached_ordinals"]
    if not isinstance(ordinals, list) or not all(isinstance(item, int) and not isinstance(item, bool) for item in ordinals):
        raise InvalidRunRecord("stage1.attached_ordinals must be a list of integers")
    sealed = [case["ordinal"] for case in cases if case["case_status"] in SEALED_STATUSES]
    remaining_only = runner["remaining_only"]
    if remaining_only:
        if status != "not_applicable":
            raise InvalidRunRecord("remaining_only runs do not attach stage 1")
    elif sealed and status == "not_applicable":
        raise InvalidRunRecord("a sealed run must attach or reject stage 1")
    elif not sealed and status == "attached":
        raise InvalidRunRecord("stage 1 cannot attach before a case is sealed")
    if status == "attached":
        if ordinals != sealed:
            raise InvalidRunRecord("attached stage 1 must cover every sealed case")
        if stage1["tool_alignment"] not in {"matched", "differ"}:
            raise InvalidRunRecord("attached stage 1 needs tool_alignment")
        if stage1["reason"] is not None:
            raise InvalidRunRecord("attached stage 1 has no rejection reason")
        _sha(stage1["source_sha256"], "stage1.source_sha256")
    else:
        if ordinals:
            raise InvalidRunRecord("only attached stage 1 has ordinals")
        if stage1["tool_alignment"] is not None:
            raise InvalidRunRecord("tool_alignment belongs to an attached stage 1")
        if status == "not_applicable":
            if stage1["source_sha256"] is not None or stage1["reason"] is not None:
                raise InvalidRunRecord("stage 1 was not captured")
        else:
            _nonempty(stage1["reason"], "stage1.reason")
            if stage1["reason"] == "iterator_failed":
                if stage1["source_sha256"] is not None:
                    raise InvalidRunRecord(
                        "iterator_failed does not store an export hash"
                    )
            else:
                _sha(stage1["source_sha256"], "stage1.source_sha256")


def _validate_case_stage_payloads(stage1: dict, cases: list[dict]) -> None:
    attached = set(stage1["attached_ordinals"])
    for case in cases:
        ordinal = case["ordinal"]
        names = [metric["name"] for metric in case["stage1_metrics"]]
        if ordinal in attached:
            if names != list(STAGE1_METRIC_NAMES):
                raise InvalidRunRecord(f"case {ordinal} stage-1 metrics are incomplete")
            _validate_trace(case["stage1_trace"], ordinal)
        else:
            if names or case["stage1_trace"] is not None:
                raise InvalidRunRecord(f"case {ordinal} has stage-1 evidence that was not attached")


def _validate_trace(trace: object, ordinal: int) -> None:
    if not isinstance(trace, dict):
        raise InvalidRunRecord(f"case {ordinal} stage1_trace must be an object")
    _exact_keys(trace, TRACE_FIELDS, f"case {ordinal} stage1_trace")
    _nonempty(trace["uuid"], "trace.uuid")
    _nonempty(trace["status"], "trace.status")
    start = _require_timestamp(trace["start_time"], "trace.start_time")
    end = _require_timestamp(trace["end_time"], "trace.end_time")
    if end < start:
        raise InvalidRunRecord(f"case {ordinal} trace end_time is earlier than start_time")
    if not isinstance(trace["llm_spans"], list) or not isinstance(trace["tool_spans"], list):
        raise InvalidRunRecord(f"case {ordinal} spans must be lists")
    for span in trace["llm_spans"]:
        _validate_llm_span(span, ordinal)
    for span in trace["tool_spans"]:
        _validate_tool_span(span, ordinal)


def _validate_llm_span(span: object, ordinal: int) -> None:
    if not isinstance(span, dict):
        raise InvalidRunRecord(f"case {ordinal} llm span must be an object")
    _exact_keys(span, LLM_SPAN_FIELDS, f"case {ordinal} llm span")
    for field in ("name", "model", "provider", "status"):
        _nonempty(span[field], f"llm span {field}")
    _require_timestamp(span["start_time"], "llm span start_time")
    _require_timestamp(span["end_time"], "llm span end_time")
    for field in ("input_token_count", "output_token_count"):
        if span[field] is not None:
            _whole(span[field], field)


def _validate_tool_span(span: object, ordinal: int) -> None:
    if not isinstance(span, dict):
        raise InvalidRunRecord(f"case {ordinal} tool span must be an object")
    _optional_truncation(span, TOOL_SPAN_FIELDS, f"case {ordinal} tool span")
    _nonempty(span["name"], "tool span name")
    _nonempty(span["status"], "tool span status")
    _require_timestamp(span["start_time"], "tool span start_time")
    _require_timestamp(span["end_time"], "tool span end_time")
    if span["arguments"] is not None and not isinstance(span["arguments"], (dict, str)):
        raise InvalidRunRecord("tool span arguments must be an object, string, or null")
    _validate_content(span["content"], "tool span content")


def _validate_evidence(evidence: object, index: int) -> None:
    if not isinstance(evidence, dict):
        raise InvalidRunRecord(f"case {index} tool evidence must be an object")
    _optional_truncation(evidence, EVIDENCE_FIELDS, f"case {index} tool evidence")
    if isinstance(evidence["order"], bool) or not isinstance(evidence["order"], int):
        raise InvalidRunRecord("tool evidence order must be an integer")
    if evidence["name"] is not None:
        _nonempty(evidence["name"], "tool evidence name")
    if evidence["tool_call_id"] is not None and not isinstance(evidence["tool_call_id"], str):
        raise InvalidRunRecord("tool_call_id must be a string or null")
    if evidence["arguments"] is not None and not isinstance(evidence["arguments"], dict):
        raise InvalidRunRecord("tool evidence arguments must be an object or null")
    if evidence["status"] is not None and not isinstance(evidence["status"], str):
        raise InvalidRunRecord("tool evidence status must be a string or null")
    if evidence["outcome"] not in OUTCOMES:
        raise InvalidRunRecord(f"tool outcome is invalid: {evidence['outcome']!r}")
    if evidence["result_name"] is not None and not isinstance(evidence["result_name"], str):
        raise InvalidRunRecord("result_name must be a string or null")
    if not isinstance(evidence["result_observed"], bool) or not isinstance(evidence["matched"], bool):
        raise InvalidRunRecord("result_observed and matched must be booleans")
    _validate_content(evidence["content"], "tool evidence content")


def _validate_content(content: object, label: str) -> None:
    if content is None:
        return
    if isinstance(content, str):
        if len(content) > CONTENT_LIMIT:
            raise InvalidRunRecord(f"{label} exceeds {CONTENT_LIMIT} characters")
        return
    if isinstance(content, (dict, list)):
        try:
            text = _canonical_json(content)
        except (TypeError, ValueError) as exc:
            raise InvalidRunRecord(f"{label} must be JSON data or null") from exc
        if len(text) > CONTENT_LIMIT:
            raise InvalidRunRecord(f"{label} exceeds {CONTENT_LIMIT} characters")
        return
    if isinstance(content, (int, float, bool)) and not isinstance(content, bool):
        return
    if isinstance(content, bool):
        return
    raise InvalidRunRecord(f"{label} must be JSON data or null")


def _validate_called_tool(call: object, index: int) -> None:
    if not isinstance(call, dict):
        raise InvalidRunRecord(f"case {index} stage-2 tool call must be an object")
    _exact_keys(call, {"name", "arguments"}, f"case {index} stage-2 tool")
    _nonempty(call["name"], "stage-2 tool name")
    if not isinstance(call["arguments"], dict):
        raise InvalidRunRecord("stage-2 tool arguments must be an object")


def _validate_expected_tools(tools: object, index: int) -> None:
    if not isinstance(tools, list):
        raise InvalidRunRecord(f"case {index} expected_tools must be a list")
    for tool in tools:
        if not isinstance(tool, dict):
            raise InvalidRunRecord("expected tool must be an object")
        _exact_keys(tool, {"name", "arguments"}, "expected tool")
        _nonempty(tool["name"], "expected tool name")
        if not isinstance(tool["arguments"], dict):
            raise InvalidRunRecord("expected tool arguments must be an object")


def _validate_metric_list(
    metrics: object,
    index: int,
    label: str,
    allowed_names: list[str],
    thresholds: dict[str, Any],
    *,
    exact: bool,
    empty: bool,
) -> None:
    if not isinstance(metrics, list):
        raise InvalidRunRecord(f"case {index} {label} must be a list")
    names = []
    for metric in metrics:
        if not isinstance(metric, dict):
            raise InvalidRunRecord(f"case {index} metric must be an object")
        _exact_keys(metric, METRIC_FIELDS, f"case {index} metric")
        name = metric["name"]
        if name not in allowed_names:
            raise InvalidRunRecord(f"metric {name!r} is not valid for {label}")
        if name in names:
            raise InvalidRunRecord(f"duplicate metric {name!r}")
        names.append(name)
        if name not in thresholds:
            raise InvalidRunRecord(f"metric {name!r} is not in the run configuration")
        if metric["threshold"] != thresholds[name]:
            raise InvalidRunRecord(f"metric {name!r} threshold does not match configuration")
        if metric["success"] is not None and not isinstance(metric["success"], bool):
            raise InvalidRunRecord("metric success must be a boolean or null")
        if metric["score"] is not None:
            _number(metric["score"], f"{name} score")
        if metric["reason"] is not None and not isinstance(metric["reason"], str):
            raise InvalidRunRecord("metric reason must be a string or null")
        if metric["evaluation_model"] is not None and not isinstance(metric["evaluation_model"], str):
            raise InvalidRunRecord("evaluation_model must be a string or null")
        if metric["error"] is not None and not isinstance(metric["error"], str):
            raise InvalidRunRecord("metric error must be a string or null")
    if exact and names != allowed_names:
        raise InvalidRunRecord(f"case {index} {label} does not match the configured metrics")
    if empty and metrics:
        raise InvalidRunRecord(f"case {index} {label} must be empty")
    if names != [name for name in allowed_names if name in names]:
        raise InvalidRunRecord(f"case {index} {label} is out of order")


def _validate_error_object(error: object, label: str) -> None:
    if not isinstance(error, dict):
        raise InvalidRunRecord(f"{label} must be an object")
    _exact_keys(error, {"error_type", "error_message"}, label)
    _nonempty(error["error_type"], f"{label}.error_type")
    _nonempty(error["error_message"], f"{label}.error_message")


def _status_rules(run: dict, cases: list[dict]) -> None:
    sealed = [case for case in cases if case["case_status"] in SEALED_STATUSES]
    status = run["status"]
    seen_unsealed = False
    for case in cases:
        if case["case_status"] in SEALED_STATUSES:
            if seen_unsealed:
                raise InvalidRunRecord("sealed cases stay in a prefix")
        else:
            seen_unsealed = True
    if status == "completed":
        if any(case["case_status"] != "completed" for case in cases):
            raise InvalidRunRecord("a completed run contains only completed cases")
    elif status == "failed":
        if sealed or not any(case["case_status"] == "agent_failed" for case in cases):
            raise InvalidRunRecord("a failed run has an agent failure and no sealed case")
    elif not sealed or all(case["case_status"] == "completed" for case in cases):
        raise InvalidRunRecord("a partial run has sealed evidence and unfinished cases")
    failure = run["failure"]
    if isinstance(failure, dict) and failure.get("case_ordinal") is not None:
        ordinal = failure["case_ordinal"]
        if not _is_strict_int(ordinal):
            raise InvalidRunRecord("failure.case_ordinal must be an integer")
        if ordinal < 0 or ordinal >= len(cases):
            raise InvalidRunRecord("failure.case_ordinal is outside the case list")
        if failure["phase"] == "agent":
            failed = cases[ordinal]
            if failed["case_status"] != "agent_failed":
                raise InvalidRunRecord("agent failure ordinal is not the failed case")


def _stage1_metrics(metrics: object) -> list[dict] | None:
    if not isinstance(metrics, list):
        return None
    copied = []
    for metric in metrics:
        if not isinstance(metric, dict) or not isinstance(metric.get("name"), str):
            return None
        copied.append(
            {
                "name": metric["name"],
                "threshold": metric.get("threshold"),
                "success": metric.get("success"),
                "score": metric.get("score"),
                "reason": metric.get("reason"),
                "evaluation_model": metric.get("evaluationModel"),
                "error": metric.get("error"),
            }
        )
    if [item["name"] for item in copied] != list(STAGE1_METRIC_NAMES):
        return None
    return copied


def _normalize_token_count(value: object, label: str) -> int | None:
    """Return a token count as null or a non-negative integer.

    DeepEval declares these counts as optional floats. A finite float is
    accepted only when it is already a whole number, and only then converted.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise InvalidRunRecord(f"{label} must be an integer")
    if isinstance(value, int):
        if value < 0:
            raise InvalidRunRecord(f"{label} must be zero or positive")
        return value
    if isinstance(value, float):
        if value != value or value in {float("inf"), float("-inf")}:
            raise InvalidRunRecord(f"{label} must be finite")
        if not value.is_integer():
            raise InvalidRunRecord(f"{label} must be a whole number")
        if value < 0:
            raise InvalidRunRecord(f"{label} must be zero or positive")
        return int(value)
    raise InvalidRunRecord(f"{label} must be an integer")


def _minimize_trace(trace: object) -> dict | None:
    if not isinstance(trace, dict):
        return None
    for field in ("uuid", "status", "startTime", "endTime"):
        if not isinstance(trace.get(field), str) or not trace[field]:
            return None
    try:
        _parse_timestamp(trace["startTime"], "startTime")
        _parse_timestamp(trace["endTime"], "endTime")
    except InvalidRunRecord:
        return None
    llm_spans = []
    for span in trace.get("llmSpans") or []:
        if not isinstance(span, dict):
            return None
        llm_spans.append(
            {
                "name": span.get("name"),
                "model": span.get("model"),
                "provider": span.get("provider"),
                "status": span.get("status"),
                "start_time": span.get("startTime"),
                "end_time": span.get("endTime"),
                "input_token_count": _normalize_token_count(
                    span.get("inputTokenCount"),
                    "input_token_count",
                ),
                "output_token_count": _normalize_token_count(
                    span.get("outputTokenCount"),
                    "output_token_count",
                ),
            }
        )
    tool_spans = []
    for span in trace.get("toolSpans") or []:
        if not isinstance(span, dict):
            return None
        minimized_span = {
            "name": span.get("name"),
            "status": span.get("status"),
            "start_time": span.get("startTime"),
            "end_time": span.get("endTime"),
            "arguments": _plain_payload(span.get("input")),
            "content": _plain_payload(span.get("output")),
        }
        _truncate_field(minimized_span, "content")
        tool_spans.append(minimized_span)
    return {
        "uuid": trace["uuid"],
        "status": trace["status"],
        "start_time": trace["startTime"],
        "end_time": trace["endTime"],
        "llm_spans": llm_spans,
        "tool_spans": tool_spans,
    }


def _plain_payload(value: object) -> object:
    if isinstance(value, str):
        if "reasoning_content" in value:
            return None
        return value
    if isinstance(value, dict) and ("messages" in value or _contains_key(value, "reasoning_content")):
        return None
    if isinstance(value, (dict, list, int, float, bool)) or value is None:
        return value
    return None


def _select_cases(cases: list[dict], export_count: int) -> list[dict] | None:
    if any(not isinstance(case, dict) for case in cases):
        raise InvalidRunRecord("cases must be objects")
    prefix = 0
    for case in cases:
        if case.get("case_status") in SEALED_STATUSES:
            prefix += 1
            continue
        break
    if any(case.get("case_status") in SEALED_STATUSES for case in cases[prefix:]):
        return None
    all_sealed = bool(cases) and prefix == len(cases)
    if all_sealed and export_count == len(cases):
        return cases
    if prefix and export_count == prefix and prefix != len(cases):
        return cases[:prefix]
    if not cases and export_count == 0:
        return []
    return None


def _export_tool_names(tools: object) -> list[object]:
    if tools is None:
        return []
    if not isinstance(tools, list):
        return []
    return [item.get("name") if isinstance(item, dict) else None for item in tools]


def _evidence_names(evidence: object) -> list[object]:
    if not isinstance(evidence, list):
        return []
    return [item.get("name") if isinstance(item, dict) else None for item in evidence]


def _window_bounds(window: dict) -> tuple[datetime, datetime]:
    if "started_at" not in window or "captured_at" not in window:
        raise InvalidRunRecord("window needs started_at and captured_at")
    started = _parse_timestamp(window["started_at"], "window.started_at")
    captured = _parse_timestamp(window["captured_at"], "window.captured_at")
    return started - WINDOW_SLACK, captured + WINDOW_SLACK


def _rejection(digest: str | None, reason: str) -> dict:
    return {
        "status": "rejected",
        "source_sha256": digest,
        "attached_ordinals": [],
        "reason": reason,
        "tool_alignment": None,
        "case_stage1": [],
    }


def _truncate_run(run: dict) -> None:
    cases = run.get("cases")
    if not isinstance(cases, list):
        return
    for case in cases:
        if not isinstance(case, dict):
            continue
        evidence = case.get("tool_evidence")
        if isinstance(evidence, list):
            for item in evidence:
                if isinstance(item, dict):
                    _truncate_field(item, "content")
        trace = case.get("stage1_trace")
        if isinstance(trace, dict):
            for span in trace.get("tool_spans") or []:
                if isinstance(span, dict):
                    _truncate_field(span, "content")


def _truncate_field(container: dict, key: str) -> None:
    text = _content_text(container.get(key))
    if text is None or len(text) <= CONTENT_LIMIT:
        return
    stored = _truncate_text(text)
    container[key] = stored["content"]
    container["truncated"] = True
    container["content_sha256"] = stored["content_sha256"]


def _content_text(value: object) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, (dict, list)):
        try:
            return _canonical_json(value)
        except (TypeError, ValueError):
            return None
    return None


def _canonical_json(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _truncate_text(value: str) -> dict:
    return {
        "content": value[:CONTENT_PREFIX],
        "content_sha256": hashlib.sha256(value.encode("utf-8")).hexdigest(),
    }


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _optional_truncation(value: dict, base_fields: frozenset[str], label: str) -> None:
    keys = set(value)
    if "truncated" in keys or "content_sha256" in keys:
        if value.get("truncated") is not True or "content_sha256" not in value:
            raise InvalidRunRecord(f"{label} truncation fields are incomplete")
        _sha(value["content_sha256"], "content_sha256")
        content = value.get("content")
        if not isinstance(content, str) or len(content) > CONTENT_PREFIX:
            raise InvalidRunRecord(f"{label} truncated content must be a short string")
        _exact_keys(value, base_fields | {"truncated", "content_sha256"}, label)
        return
    _exact_keys(value, base_fields, label)


def _ensure_index(directory: Path) -> dict:
    scanned = _scan(directory)
    readable, current = _read_index(directory)
    if not readable or current != scanned:
        _atomic_write(directory / "index.json", _dump(scanned))
    return scanned


def _scan(directory: Path) -> dict:
    runs = []
    unreadable = []
    if directory.exists():
        for path in sorted(directory.glob("*.json")):
            if path.name == "index.json" or path.name.startswith("index.corrupt-"):
                continue
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                validate_run(loaded)
                if path.name != f"{loaded['run_id']}.json":
                    raise InvalidRunRecord("file name does not match run_id")
            except (OSError, json.JSONDecodeError, RunStoreError):
                unreadable.append(path.name)
                continue
            runs.append(_summary(loaded))
    runs.sort(key=lambda item: item["run_id"])
    runs.sort(key=lambda item: _parse_timestamp(item["created_at"], "created_at"), reverse=True)
    return {
        "schema_version": INDEX_VERSION,
        "runs": runs,
        "unreadable": unreadable,
    }


def _summary(run: dict) -> dict:
    sealed = sum(1 for case in run["cases"] if case["case_status"] in SEALED_STATUSES)
    return {
        "run_id": run["run_id"],
        "created_at": run["created_at"],
        "status": run["status"],
        "dataset_id": run["dataset"]["id"],
        "case_count": run["dataset"]["case_count"],
        "sealed_cases": sealed,
        "schema_version": run["schema_version"],
    }


def _read_index(directory: Path) -> tuple[bool, dict | None]:
    path = directory / "index.json"
    if not path.exists():
        return False, None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        _quarantine_index(path)
        return False, None
    if not _index_shape(loaded):
        _quarantine_index(path)
        return False, None
    return True, loaded


def _index_shape(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    if set(value) != {"schema_version", "runs", "unreadable"}:
        return False
    if value["schema_version"] != INDEX_VERSION:
        return False
    if not isinstance(value["runs"], list) or not isinstance(value["unreadable"], list):
        return False
    for summary in value["runs"]:
        if not isinstance(summary, dict) or set(summary) != SUMMARY_FIELDS:
            return False
    if not all(isinstance(name, str) for name in value["unreadable"]):
        return False
    return True


def _quarantine_index(path: Path) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = path.with_name(f"index.corrupt-{stamp}.json")
    os.replace(path, target)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f"{path.name}.tmp"
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def _dump(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _json_copy(run: dict) -> dict:
    try:
        return json.loads(json.dumps(run, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise InvalidRunRecord("run is not JSON data") from exc


def _directory(root: Path | str, *, create: bool) -> Path:
    directory = Path(root)
    if directory.exists() and not directory.is_dir():
        raise RunStoreError(f"run root is not a directory: {directory}")
    if create:
        directory.mkdir(parents=True, exist_ok=True)
    return directory.resolve()


def _run_path(directory: Path, run_id: str) -> Path:
    _validate_run_id(run_id)
    root = directory.resolve()
    path = (root / f"{run_id}.json").resolve()
    if path.parent != root:
        raise InvalidRunId(f"run id escapes the store: {run_id}")
    return path


def _validate_run_id(run_id: object) -> None:
    if not isinstance(run_id, str) or RUN_ID_RE.fullmatch(run_id) is None:
        raise InvalidRunId(f"run id must be a lowercase UUID version 4: {run_id!r}")


def _exact_keys(value: dict, expected: frozenset[str] | set[str], label: str, *, allow_subset: bool = False) -> None:
    keys = set(value)
    expected_keys = set(expected)
    if allow_subset:
        extra = keys - expected_keys
        if extra:
            raise InvalidRunRecord(f"{label} has unknown fields: {', '.join(sorted(extra))}")
        return
    if keys != expected_keys:
        missing = expected_keys - keys
        extra = keys - expected_keys
        detail = []
        if missing:
            detail.append("missing " + ", ".join(sorted(missing)))
        if extra:
            detail.append("unknown " + ", ".join(sorted(extra)))
        raise InvalidRunRecord(f"{label} fields are incorrect: {'; '.join(detail)}")


def _nonempty(value: object, label: str) -> None:
    if not isinstance(value, str) or not value:
        raise InvalidRunRecord(f"{label} must be a non-empty string")


def _sha(value: object, label: str) -> None:
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise InvalidRunRecord(f"{label} must be a hex digest")


def _number(value: object, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidRunRecord(f"{label} must be a number")
    if isinstance(value, float) and value != value or value in {float('inf'), float('-inf')}:
        raise InvalidRunRecord(f"{label} must be finite")


def _whole(value: object, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidRunRecord(f"{label} must be an integer")
    if value < 0:
        raise InvalidRunRecord(f"{label} must be zero or positive")


def _string_list(value: object, label: str) -> None:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise InvalidRunRecord(f"{label} must be a list of strings")


def _require_timestamp(value: object, label: str) -> datetime:
    return _parse_timestamp(value, label)


def _parse_timestamp(value: object, label: str) -> datetime:
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str):
        text = value[:-1] + "+00:00" if value.endswith("Z") else value
        try:
            moment = datetime.fromisoformat(text)
        except ValueError as exc:
            raise InvalidRunRecord(f"{label} is not a timestamp") from exc
    else:
        raise InvalidRunRecord(f"{label} is not a timestamp")
    if moment.tzinfo is None:
        raise InvalidRunRecord(f"{label} needs a timezone")
    return moment


def _contains_key(value: object, key: str) -> bool:
    if isinstance(value, dict):
        if key in value:
            return True
        return any(_contains_key(item, key) for item in value.values())
    if isinstance(value, list):
        return any(_contains_key(item, key) for item in value)
    return False

