"""Build an AgentEval run record from a runner that has already finished its cases.

This module does not call the refund agent, DeepEval, or a model. The runner
passes in the answers, tool evidence, stage-1 bytes, and stage-2 verdicts it
already collected. A record is written only by save_run.
"""

from __future__ import annotations

import hashlib
import inspect
import json
from datetime import datetime
from pathlib import Path

if __package__:
    from .run_store import (
        DATASET_ID,
        DATASET_PLANS,
        SCHEMA_VERSION,
        SEALED_STATUSES,
        STAGE1_METRIC_NAMES,
        V1_DATASET_ID,
        associate_stage1,
        compute_aggregates,
        new_run_id,
        save_run,
        InvalidRunRecord,
        RunStoreError,
    )
    from .profiles import PROFILE_RECORD_IDS
    from .trace_evidence import extract_trace_evidence
else:
    from run_store import (
        DATASET_ID,
        DATASET_PLANS,
        SCHEMA_VERSION,
        SEALED_STATUSES,
        STAGE1_METRIC_NAMES,
        V1_DATASET_ID,
        associate_stage1,
        compute_aggregates,
        new_run_id,
        save_run,
        InvalidRunRecord,
        RunStoreError,
    )
    from profiles import PROFILE_RECORD_IDS
    from trace_evidence import extract_trace_evidence

ENTRYPOINT = "evaluations/eval_all.py"
STAGE1_HEADER = (
    "status",
    "source_sha256",
    "attached_ordinals",
    "reason",
    "tool_alignment",
)


class RunNotSaved(RunStoreError):
    """The runner finished its work, but no run file was written."""


def default_store_root() -> Path:
    """Return the repository's run directory without creating it."""
    return Path(__file__).resolve().parents[1] / "evaluation_runs"


def prompt_digest(prompt: str) -> str:
    """Hash the unversioned system prompt. The text itself is not stored."""
    if not isinstance(prompt, str):
        raise InvalidRunRecord("prompt text must be a string")
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def aware_timestamp(moment: datetime | None = None) -> str:
    """Return a timezone-aware ISO timestamp."""
    current = datetime.now().astimezone() if moment is None else moment
    if current.tzinfo is None:
        raise InvalidRunRecord("timestamps need a timezone")
    return current.isoformat()


def read_export(path: Path | str) -> bytes | None:
    """Read a stage-1 export. A missing or unreadable file is not created."""
    try:
        return Path(path).read_bytes()
    except OSError:
        return None


def saved_message(path: Path) -> str:
    return f"Saved evaluation run {path.stem} to {path}"


def unsaved_message(exc: BaseException) -> str:
    return f"Evaluation run was not saved: {exc}"


def close_suspended_iterator(iterator) -> None:
    """Close a generator that is still paused at yield.

    A for-loop that exits through break does not close a generator it does
    not own. Closing raises GeneratorExit at that yield. Code after the
    generator's own loop does not run.
    """
    if not inspect.isgenerator(iterator):
        return
    if inspect.getgeneratorstate(iterator) == inspect.GEN_CLOSED:
        return
    iterator.close()


def stored_trace_from_api(trace: dict) -> dict | None:
    """Minimize one DeepEval trace API object into the stored trace shape."""
    try:
        from .run_store import _minimize_trace
    except ImportError:
        from run_store import _minimize_trace
    if not isinstance(trace, dict):
        return None
    return _minimize_trace(trace)


def consume_until_break(iterator, on_item) -> bool:
    """Pass each item to on_item. Return whether the iterator finished itself.

    on_item(index, item) returns False to stop. DeepEval writes
    .deepeval/.latest_run_full.json only after evals_iterator's yield loop,
    which is this True result. A referenced generator stays suspended at
    yield across break, so it is closed before this function returns.
    That close does not run the generator's finalization.
    """
    finalized = False
    try:
        for index, item in enumerate(iterator, start=1):
            if on_item(index, item) is False:
                break
        else:
            finalized = True
    finally:
        if not finalized:
            close_suspended_iterator(iterator)
    return finalized


def commit_run(run: dict, root: Path | str) -> Path:
    """Write one finished record. The path is returned only after the file is in place."""
    return save_run(run, root)


def plan_cases(goldens: list[dict], record_ids: list[str] | None = None) -> list[dict]:
    """One not-run slot per golden, in the dataset's order."""
    if record_ids is not None and len(record_ids) != len(goldens):
        raise InvalidRunRecord("record ids must match the case list")
    cases = []
    for ordinal, golden in enumerate(goldens):
        cases.append(
            {
                "ordinal": ordinal,
                "record_id": None if record_ids is None else record_ids[ordinal],
                "case_status": "not_run",
                "input": golden["input"],
                "expected_output": golden["expected_output"],
                "expected_tools": golden["expected_tools"],
                "thread_id": None,
                "answer": None,
                "conversation": None,
                "error": None,
                "tool_evidence": None,
                "stage2_tools_called": None,
                "stage1_metrics": [],
                "stage2_metrics": [],
                "stage1_trace": None,
            }
        )
    return cases


def error_record(exc: BaseException) -> dict:
    message = str(exc).strip()
    if not message:
        message = type(exc).__name__
    return {"error_type": type(exc).__name__, "error_message": message}


def metric_verdict(metric: object) -> dict:
    """Copy one DeepEval verdict. Verbose logs and reasoning are omitted."""

    def read(*names: str):
        if isinstance(metric, dict):
            for name in names:
                if name in metric:
                    return metric[name]
            return None
        for name in names:
            if hasattr(metric, name):
                value = getattr(metric, name)
                if not callable(value):
                    return value
        return None

    error = read("error")
    if error is not None and not isinstance(error, str):
        error = str(error)
    return {
        "name": read("name"),
        "threshold": read("threshold"),
        "success": read("success"),
        "score": read("score"),
        "reason": read("reason"),
        "evaluation_model": read("evaluation_model", "evaluationModel"),
        "error": error,
    }


class EvaluationRun:
    """Collect seven case slots and the stage headers for one runner invocation."""

    def __init__(
        self,
        *,
        run_id: str,
        created_at: str,
        started_at: str,
        agent_clock_date: str,
        remaining_only: bool,
        dataset_id: str = DATASET_ID,
        dataset_version: str | None = None,
        dataset_v1_used: bool = False,
        dataset_reference_date: str | None = None,
        configuration: dict,
        agent: dict,
        answer_formatter: dict,
        judge: dict,
        prompt_sha256: str,
        cases: list[dict],
        profile_name: str | None = None,
    ):
        self.run_id = run_id
        self.created_at = created_at
        self.started_at = started_at
        self.agent_clock_date = agent_clock_date
        self.remaining_only = remaining_only
        self.dataset_id = dataset_id
        self.dataset_version = dataset_version
        self.dataset_v1_used = dataset_v1_used
        self.dataset_reference_date = dataset_reference_date
        self.configuration = configuration
        self.agent = agent
        self.answer_formatter = answer_formatter
        self.judge = judge
        self.prompt_sha256 = prompt_sha256
        self.cases = cases
        self.profile_name = profile_name
        self.failure = None
        self.stage1 = None
        self._stage1_missing = False
        self._trace_failed = False
        self._pending_traces = {}

    def has_sealed_case(self) -> bool:
        return any(case["case_status"] in SEALED_STATUSES for case in self.cases)

    def needs_stage1_export(self) -> bool:
        """Stage 1 is read only after a full run has sealed a case."""
        if self.remaining_only:
            return False
        return any(case["case_status"] in SEALED_STATUSES for case in self.cases)

    def seal(
        self,
        ordinal: int,
        *,
        thread_id: str,
        answer: str,
        conversation: bool,
        messages: object,
        tools_called: list[dict],
    ) -> None:
        """Seal a case only after both the agent and the answer step returned."""
        case = self._open_case(ordinal)
        evidence = extract_trace_evidence(messages)
        case["case_status"] = "agent_completed"
        case["thread_id"] = thread_id
        case["answer"] = answer
        case["conversation"] = conversation
        case["error"] = None
        case["tool_evidence"] = evidence
        case["stage2_tools_called"] = tools_called
        case["stage1_metrics"] = []
        case["stage2_metrics"] = []
        case["stage1_trace"] = None

    def remember_trace(self, ordinal: int, trace: dict | None) -> None:
        """Keep the trace captured for one case. This does not judge it."""
        if not isinstance(ordinal, int) or isinstance(ordinal, bool):
            raise InvalidRunRecord("trace ordinal must be an integer")
        if ordinal < 0 or ordinal >= len(self.cases):
            raise InvalidRunRecord("trace ordinal is outside the case list")
        self._pending_traces[ordinal] = trace

    def fail_agent(self, ordinal: int, exc: BaseException) -> None:
        """Record the raising case and leave every later case not_run."""
        case = self._open_case(ordinal)
        case["case_status"] = "agent_failed"
        case["thread_id"] = None
        case["answer"] = None
        case["conversation"] = None
        case["error"] = error_record(exc)
        case["tool_evidence"] = None
        case["stage2_tools_called"] = None
        case["stage1_metrics"] = []
        case["stage2_metrics"] = []
        case["stage1_trace"] = None
        self.failure = {
            "phase": "agent",
            "case_ordinal": ordinal,
            "error_type": type(exc).__name__,
            "error_message": error_record(exc)["error_message"],
        }

    def fail_trace(self, exc: BaseException) -> None:
        """The agent returned. A later trace metric raised before the export was written."""
        if not self.has_sealed_case():
            raise ValueError("a trace failure needs a sealed case")
        self._trace_failed = True
        self.failure = _failure("judge", exc)

    def capture_stage1(
        self,
        export_bytes: bytes | None,
        captured_at: str | None,
        export_finalized: bool = True,
    ) -> None:
        """Attach or reject a stage-1 export. Rejection keeps the case evidence.

        export_finalized is true only after the stage-1 iterator ran the code
        that writes its export. An interrupted iterator leaves any file on
        disk belonging to an earlier run. Those bytes keep their real hash
        and are not attached. Missing bytes are not replaced with a hash.
        A trace failure after a sealed case is stored as iterator_failed
        with no hash when the export is absent.
        """
        if not self.needs_stage1_export():
            self.stage1 = _not_applicable()
            self._stage1_missing = False
            self._clear_stage1_payloads()
            return
        if not isinstance(export_bytes, bytes):
            if self._trace_failed:
                self.stage1 = {
                    "status": "rejected",
                    "source_sha256": None,
                    "attached_ordinals": [],
                    "reason": "iterator_failed",
                    "tool_alignment": None,
                }
                self._stage1_missing = False
                self._clear_stage1_payloads()
                return
            self.stage1 = None
            self._stage1_missing = True
            self._clear_stage1_payloads()
            return
        if not export_finalized:
            self._stage1_missing = False
            self.stage1 = {
                "status": "rejected",
                "source_sha256": hashlib.sha256(export_bytes).hexdigest(),
                "attached_ordinals": [],
                "reason": "iterator_not_finalized",
                "tool_alignment": None,
            }
            self._clear_stage1_payloads()
            return
        if not isinstance(captured_at, str) or not captured_at:
            raise RunNotSaved("the stage-1 capture time was not recorded")
        association = associate_stage1(
            export_bytes,
            self.cases,
            {"started_at": self.started_at, "captured_at": captured_at},
        )
        if association["status"] == "rejected" and not association["source_sha256"]:
            self.stage1 = None
            self._stage1_missing = True
            self._clear_stage1_payloads()
            return
        self._stage1_missing = False
        self.stage1 = {key: association[key] for key in STAGE1_HEADER}
        attached = {
            item["ordinal"]: item for item in association["case_stage1"]
        }
        for case in self.cases:
            item = attached.get(case["ordinal"])
            if item is None:
                case["stage1_metrics"] = []
                case["stage1_trace"] = None
            else:
                case["stage1_metrics"] = item["stage1_metrics"]
                case["stage1_trace"] = item["stage1_trace"]

    def attach_collected_traces(self) -> None:
        """Copy the four trace-metric verdicts already stored on stage 2.

        Those verdicts come from the one DeepEval call. This does not measure
        them again. Stage 1 stays unattached unless every sealed case has its
        trace and those four verdicts.
        """
        if not self.needs_stage1_export():
            self.stage1 = _not_applicable()
            self._stage1_missing = False
            self._clear_stage1_payloads()
            return
        sealed = [
            case for case in self.cases if case["case_status"] in SEALED_STATUSES
        ]
        payload = []
        complete = True
        for case in sealed:
            trace = self._pending_traces.get(case["ordinal"])
            metrics = case.get("stage2_metrics") or []
            names = [metric["name"] for metric in metrics]
            if trace is None or names[: len(STAGE1_METRIC_NAMES)] != list(
                STAGE1_METRIC_NAMES
            ):
                complete = False
                break
            payload.append(
                {
                    "ordinal": case["ordinal"],
                    "stage1_metrics": [
                        metric_verdict(metric)
                        for metric in metrics[: len(STAGE1_METRIC_NAMES)]
                    ],
                    "stage1_trace": trace,
                }
            )
        encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        digest = hashlib.sha256(encoded).hexdigest()
        self._stage1_missing = False
        if not complete:
            self.stage1 = {
                "status": "rejected",
                "source_sha256": digest,
                "attached_ordinals": [],
                "reason": "trace_metrics_incomplete",
                "tool_alignment": None,
            }
            self._clear_stage1_payloads()
            return
        alignment = "matched"
        for case, item in zip(sealed, payload):
            span_names = [
                span.get("name")
                for span in item["stage1_trace"].get("tool_spans") or []
            ]
            evidence_names = [
                item_evidence.get("name") if isinstance(item_evidence, dict) else None
                for item_evidence in (case.get("tool_evidence") or [])
            ]
            if span_names != evidence_names:
                alignment = "differ"
        self.stage1 = {
            "status": "attached",
            "source_sha256": digest,
            "attached_ordinals": [case["ordinal"] for case in sealed],
            "reason": None,
            "tool_alignment": alignment,
        }
        for case, item in zip(sealed, payload):
            case["stage1_metrics"] = item["stage1_metrics"]
            case["stage1_trace"] = item["stage1_trace"]

    def apply_stage2(self, results: list[dict]) -> None:
        """Copy a returned judge result onto sealed cases, in case order."""
        sealed = [case for case in self.cases if case["case_status"] in SEALED_STATUSES]
        ordered = _order_results(results, len(sealed))
        if any(not isinstance(item, dict) for item in ordered):
            raise ValueError("judge results must be objects")
        if len(ordered) != len(sealed):
            raise ValueError(
                f"judge returned {len(ordered)} results for {len(sealed)} sealed cases"
            )
        config_names = [metric["name"] for metric in self.configuration["metrics"]]
        prepared = []
        for case, result in zip(sealed, ordered):
            reported = result.get("input")
            if reported is not None and reported != case["input"]:
                raise ValueError(
                    f"judge result {case['ordinal']} does not match the case input"
                )
            metrics = [metric_verdict(metric) for metric in result.get("metrics") or []]
            names = [metric["name"] for metric in metrics]
            if names != config_names:
                raise ValueError("judge metric names do not match the configured metrics")
            prepared.append(metrics)
        for case, metrics in zip(sealed, prepared):
            case["stage2_metrics"] = metrics
            case["case_status"] = "completed"
            case["error"] = None

    def record_stage2_progress(self, rows: list[list[dict]], exc: BaseException) -> None:
        """Keep judge verdicts that already returned, and record the metric that raised.

        rows follows sealed-case order. Each row is a prefix of the configured
        metrics. A metric that raised has an error string and no score.
        Later sealed cases with an empty row stay agent_completed.
        """
        sealed = [case for case in self.cases if case["case_status"] in SEALED_STATUSES]
        if len(rows) > len(sealed):
            raise ValueError(
                f"judge progress has {len(rows)} rows for {len(sealed)} sealed cases"
            )
        config_names = [metric["name"] for metric in self.configuration["metrics"]]
        prepared: list[tuple[dict, list[dict]]] = []
        for case, row in zip(sealed, rows):
            if not isinstance(row, list):
                raise ValueError("judge progress rows must be lists")
            metrics = [metric_verdict(metric) for metric in row]
            names = [metric["name"] for metric in metrics]
            if names != config_names[: len(names)]:
                raise ValueError("judge progress is not a prefix of the configured metrics")
            for metric in metrics:
                if (
                    metric["error"]
                    and metric["score"] is not None
                    and metric["success"] is None
                ):
                    raise ValueError("a failed metric cannot carry a score")
            prepared.append((case, metrics))
        for case, metrics in prepared:
            if not metrics:
                continue
            names = [metric["name"] for metric in metrics]
            failed = any(metric["error"] for metric in metrics) or names != config_names
            case["stage2_metrics"] = metrics
            if failed:
                case["case_status"] = "judge_failed"
                case["error"] = error_record(exc)
            else:
                case["case_status"] = "completed"
                case["error"] = None
        if any(case["case_status"] != "completed" for case in self.cases):
            self.failure = _failure("judge", exc)

    def fail_judge(self, exc: BaseException) -> None:
        """Keep sealed answers and tool evidence, and leave stage 2 unscored."""
        for case in self.cases:
            if case["case_status"] in SEALED_STATUSES:
                case["case_status"] = "agent_completed"
                case["stage2_metrics"] = []
                case["error"] = None
        self.failure = _failure("judge", exc)

    def finish(
        self,
        *,
        finished_at: str,
        agent_seconds: float,
        judge_seconds: float | None,
        total_seconds: float,
    ) -> dict:
        """Return one record. Writing it is a separate save_run call."""
        if self.stage1 is None and not self.needs_stage1_export() and not self._stage1_missing:
            self.stage1 = _not_applicable()
        if self._stage1_missing or (self.needs_stage1_export() and self.stage1 is None):
            raise RunNotSaved(
                "the stage-1 export could not be read, and sealed cases "
                "cannot be stored without its hash"
            )
        plan = DATASET_PLANS.get(self.dataset_id)
        if plan is None:
            raise InvalidRunRecord(f"dataset.id is not a known dataset: {self.dataset_id!r}")
        if (
            self.dataset_version != plan["version"]
            or self.dataset_v1_used is not plan["dataset_v1_used"]
            or self.dataset_reference_date != plan["reference_date"]
        ):
            raise InvalidRunRecord(f"{self.dataset_id} plans exactly {plan['case_count']} cases")
        if self.profile_name is None:
            if len(self.cases) != plan["case_count"]:
                raise InvalidRunRecord(
                    f"{self.dataset_id} plans exactly {plan['case_count']} cases"
                )
        else:
            if self.dataset_id != V1_DATASET_ID:
                raise InvalidRunRecord("profile is valid only for agenteval-dataset-v1")
            if self.profile_name not in PROFILE_RECORD_IDS:
                raise InvalidRunRecord(f"unknown profile {self.profile_name!r}")
            expected_ids = list(PROFILE_RECORD_IDS[self.profile_name])
            actual_ids = [case["record_id"] for case in self.cases]
            if actual_ids != expected_ids:
                raise InvalidRunRecord("stored cases do not match the profile")
        if (
            plan["reference_date"] is not None
            and self.agent_clock_date != plan["reference_date"]
        ):
            raise InvalidRunRecord(
                "agent_clock_date must equal the dataset reference date"
            )
        run = {
            "schema_version": SCHEMA_VERSION,
            "run_id": self.run_id,
            "created_at": self.created_at,
            "status": self._status(),
            "failure": self.failure,
            "runner": {
                "entrypoint": ENTRYPOINT,
                "remaining_only": self.remaining_only,
            },
            "agent_clock_date": self.agent_clock_date,
            "dataset": {
                "id": self.dataset_id,
                "version": self.dataset_version,
                "case_count": plan["case_count"],
                "dataset_v1_used": self.dataset_v1_used,
                "reference_date": self.dataset_reference_date,
            },
            "agent": self.agent,
            "answer_formatter": self.answer_formatter,
            "judge": self.judge,
            "prompt": {"version": None, "sha256": self.prompt_sha256},
            "configuration": self.configuration,
            "timing": {
                "started_at": self.started_at,
                "finished_at": finished_at,
                "agent_seconds": agent_seconds,
                "judge_seconds": judge_seconds,
                "total_seconds": total_seconds,
            },
            "stage1": self.stage1,
            "cases": self.cases,
            "aggregates": compute_aggregates(self.cases),
        }
        if self.profile_name is not None:
            completed = sum(case["case_status"] == "completed" for case in self.cases)
            run["profile"] = {
                "name": self.profile_name,
                "selected_record_ids": [case["record_id"] for case in self.cases],
                "expected_count": len(self.cases),
                "completed_count": completed,
            }
        return run

    def _status(self) -> str:
        if self.failure is None:
            if all(case["case_status"] == "completed" for case in self.cases):
                return "completed"
            raise InvalidRunRecord("unfinished cases have no failure to store")
        sealed = [case for case in self.cases if case["case_status"] in SEALED_STATUSES]
        if not sealed and any(case["case_status"] == "agent_failed" for case in self.cases):
            return "failed"
        if sealed and not all(case["case_status"] == "completed" for case in self.cases):
            return "partial"
        raise InvalidRunRecord("this failure cannot be stored with the case statuses")

    def _open_case(self, ordinal: int) -> dict:
        if not isinstance(ordinal, int) or isinstance(ordinal, bool):
            raise InvalidRunRecord("case ordinal must be an integer")
        if ordinal < 0 or ordinal >= len(self.cases):
            raise InvalidRunRecord("case ordinal is outside the case list")
        case = self.cases[ordinal]
        if case["case_status"] != "not_run":
            raise InvalidRunRecord("case was already recorded")
        return case

    def _clear_stage1_payloads(self) -> None:
        for case in self.cases:
            case["stage1_metrics"] = []
            case["stage1_trace"] = None


def stage2_progress_rows(observations: list[dict], case_count: int) -> list[list[dict]]:
    """Build sealed-case rows from measure snapshots. A raise adds no score."""
    rows = []
    for index in range(case_count):
        row = []
        for item in observations:
            snapshots = item["snapshots"]
            if index < len(snapshots):
                row.append(snapshots[index])
                continue
            if item["failed_at"] == index:
                row.append(item["error_verdict"])
            break
        rows.append(row)
    return rows


def _failure(phase: str, exc: BaseException) -> dict:
    recorded = error_record(exc)
    return {
        "phase": phase,
        "case_ordinal": None,
        "error_type": recorded["error_type"],
        "error_message": recorded["error_message"],
    }


def _not_applicable() -> dict:
    return {
        "status": "not_applicable",
        "source_sha256": None,
        "attached_ordinals": [],
        "reason": None,
        "tool_alignment": None,
    }


def _order_results(results: list[dict], count: int) -> list[dict]:
    if not isinstance(results, list):
        raise ValueError("judge results must be a list")
    indexes = [item.get("index") if isinstance(item, dict) else None for item in results]
    if (
        len(results) == count
        and all(type(item) is int for item in indexes)
        and sorted(indexes) == list(range(count))
    ):
        by_index = {item["index"]: item for item in results}
        return [by_index[index] for index in range(count)]
    return list(results)
