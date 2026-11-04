"""Score the three Stage 2 metrics from the saved Stage 1 trace.

This script does not call the refund agent, format_answer, or Groq.
Run it as a fresh process after copying the Stage 1 artifact:

    New-Item -ItemType Directory -Force -Path stage1_preserved
    Copy-Item -LiteralPath .deepeval\\.latest_run_full.json -Destination stage1_preserved\\.latest_run_full.json
    .\\.venv\\Scripts\\python.exe .\\evaluations\\recover_stage2.py

DeepEval's cache is forced to recovery/stage2/deepeval_cache before DeepEval
is imported, and that directory is created first. DeepEval 4.3.1 otherwise
treats a cwd entry named .deepeval as its legacy key file and moves it into
the cache. The source file under .deepeval/ is opened for reading only.
"""

import hashlib
import json
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = PROJECT_ROOT / ".deepeval"
SOURCE_PATH = SOURCE_DIR / ".latest_run_full.json"
PRESERVE_DIR = PROJECT_ROOT / "stage1_preserved"
PRESERVE_PATH = PRESERVE_DIR / ".latest_run_full.json"
RECOVERY_ROOT = PROJECT_ROOT / "recovery" / "stage2"
RECOVERY_CACHE = RECOVERY_ROOT / "deepeval_cache"
REPORT_PATH = RECOVERY_ROOT / "recovery_report.json"
EXPECTED_CASES = 7
EXPECTED_RESULT_NAMES = {
    "Argument Correctness",
    "Tool Correctness",
    "Answer Correctness [GEval]",
}

# Bind DeepEval before any import, including the indirect import in dataset.py.
# The cache directory must already exist. Telemetry migration renames a cwd
# entry named ".deepeval" into this folder when the folder is missing, and the
# legacy key loader then opens <cache>/.deepeval as a JSON file.
os.environ["DEEPEVAL_CACHE_FOLDER"] = str(RECOVERY_CACHE.resolve())
os.environ["DEEPEVAL_DISABLE_LEGACY_KEYFILE"] = "1"
RECOVERY_CACHE.mkdir(parents=True, exist_ok=True)


class RecoveryAbort(Exception):
    """A checked failure. Results from this run are not a complete recovery."""


def _resolved_is_source(path: Path) -> bool:
    resolved = path.resolve()
    source = SOURCE_DIR.resolve()
    source_file = SOURCE_PATH.resolve()
    return (
        resolved == source
        or resolved == source_file
        or source in resolved.parents
        or source_file in resolved.parents
    )


def assert_outside_source(path: Path, label: str) -> None:
    if _resolved_is_source(path):
        raise RecoveryAbort(
            f"{label} points at the Stage 1 artifact directory: {path}"
        )


def read_bytes(path: Path) -> bytes:
    with path.open("rb") as handle:
        return handle.read()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def local_timestamp(when: datetime | None = None) -> str:
    moment = when if when is not None else datetime.now().astimezone()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=datetime.now().astimezone().tzinfo)
    return moment.isoformat(timespec="seconds")


def file_timestamp(path: Path) -> str:
    modified = datetime.fromtimestamp(path.stat().st_mtime).astimezone()
    return local_timestamp(modified)


def preservation_instructions() -> str:
    return (
        "Copy the Stage 1 artifact out of .deepeval before recovery:\n"
        f'  New-Item -ItemType Directory -Force -Path "{PRESERVE_DIR}"\n'
        f'  Copy-Item -LiteralPath "{SOURCE_PATH}" -Destination "{PRESERVE_PATH}"'
    )


def require_preservation_copy(source_bytes: bytes) -> str:
    assert_outside_source(PRESERVE_PATH, "Preservation copy")
    assert_outside_source(RECOVERY_CACHE, "Recovery cache")
    assert_outside_source(REPORT_PATH, "Recovery report")
    if not SOURCE_PATH.is_file():
        raise RecoveryAbort(f"Stage 1 artifact is missing: {SOURCE_PATH}")
    if not PRESERVE_PATH.is_file():
        raise RecoveryAbort(
            "Preservation copy was not found. Recovery will not start.\n"
            + preservation_instructions()
        )
    source_hash = sha256(source_bytes)
    copy_hash = sha256(read_bytes(PRESERVE_PATH))
    if source_hash != copy_hash:
        raise RecoveryAbort(
            "Preservation copy does not match the Stage 1 artifact. "
            "Copy it again, then rerun.\n" + preservation_instructions()
        )
    return source_hash


def last_assistant_text(trace: dict) -> str:
    spans = trace.get("llmSpans")
    if not isinstance(spans, list) or not spans:
        raise RecoveryAbort("A trace has no llmSpans.")
    text = None
    for span in spans:
        if not isinstance(span, dict):
            raise RecoveryAbort("A trace llmSpan is not an object.")
        output = span.get("output")
        if not isinstance(output, dict):
            continue
        content = output.get("content")
        if isinstance(content, str) and content.strip():
            text = content
        elif content not in (None, "", []):
            raise RecoveryAbort(
                "A trace assistant message is not stored as text."
            )
    if text is None:
        raise RecoveryAbort("A trace has no final assistant text.")
    return text


def tool_calls_from_trace(trace: dict) -> list[dict]:
    spans = trace.get("llmSpans")
    if not isinstance(spans, list):
        raise RecoveryAbort("A trace has no llmSpans list.")
    calls = []
    for span in spans:
        if not isinstance(span, dict):
            raise RecoveryAbort("A trace llmSpan is not an object.")
        output = span.get("output")
        raw_calls = []
        if isinstance(output, dict):
            raw_calls = output.get("tool_calls") or []
        if not isinstance(raw_calls, list):
            raise RecoveryAbort("A trace tool_calls field is not a list.")
        for call in raw_calls:
            if not isinstance(call, dict):
                raise RecoveryAbort("A trace tool call is not an object.")
            name = call.get("name")
            arguments = call.get("args")
            if not isinstance(name, str) or not name.strip():
                raise RecoveryAbort("A trace tool call has no name.")
            if arguments is None:
                arguments = {}
            if not isinstance(arguments, dict):
                raise RecoveryAbort(
                    f"Tool call {name} has arguments that are not an object."
                )
            calls.append(
                {
                    "name": name,
                    "input_parameters": arguments,
                }
            )
    return calls


def load_saved_cases(payload: dict) -> list[dict]:
    cases = payload.get("testCases")
    if not isinstance(cases, list):
        raise RecoveryAbort("Stage 1 artifact has no testCases list.")
    if len(cases) != EXPECTED_CASES:
        raise RecoveryAbort(
            f"Stage 1 artifact has {len(cases)} test cases. "
            f"Recovery requires exactly {EXPECTED_CASES}."
        )
    problems = []
    prepared = []
    seen_inputs = {}
    for index, case in enumerate(cases, start=1):
        label = f"case {index}"
        if not isinstance(case, dict):
            problems.append(f"{label} is not an object.")
            continue
        saved_input = case.get("input")
        if not isinstance(saved_input, str) or not saved_input.strip():
            problems.append(f"{label} has no input.")
            continue
        if saved_input in seen_inputs:
            problems.append(
                f"{label} repeats an input already used by "
                f"case {seen_inputs[saved_input]}."
            )
            continue
        seen_inputs[saved_input] = index
        trace = case.get("trace")
        if not isinstance(trace, dict):
            problems.append(f"{label} has no trace object.")
            continue
        try:
            actual_output = last_assistant_text(trace)
            tools_called = tool_calls_from_trace(trace)
        except RecoveryAbort as exc:
            problems.append(f"{label}: {exc}")
            continue
        prepared.append(
            {
                "order": index,
                "name": case.get("name")
                if isinstance(case.get("name"), str)
                else f"test_case_{index}",
                "input": saved_input,
                "actual_output": actual_output,
                "tools_called": tools_called,
            }
        )
    if problems:
        raise RecoveryAbort(
            "Saved traces are incomplete:\n"
            + "\n".join(f"- {problem}" for problem in problems)
        )
    return prepared


def metric_configurations() -> list[dict]:
    return [
        {
            "name": "Argument Correctness",
            "threshold": 0.8,
            "include_reason": True,
            "async_mode": False,
            "model": "eval_model",
        },
        {
            "name": "Tool Correctness",
            "threshold": 0.9,
            "include_reason": True,
            "evaluation_params": ["input_parameters"],
            "model": "eval_model",
        },
        {
            "name": "Answer Correctness",
            "class": "GEval",
            "threshold": 0.8,
            "verbose_mode": True,
            "model": "eval_model",
            "evaluation_params": ["input", "actual_output", "expected_output"],
            "evaluation_steps": [
                "Compare actual and expected answers for logical equivalence.",
                "Check refund eligibility, requested items, and amounts.",
                "Accept different wording when the decision is equivalent.",
            ],
        },
    ]


def import_evaluation_modules():
    if "deepeval" in sys.modules or "deepeval.constants" in sys.modules:
        raise RecoveryAbort(
            "DeepEval is already imported. Run this script in a fresh "
            "Python process so the recovery cache is selected first."
        )
    cache = str(RECOVERY_CACHE.resolve())
    if os.environ.get("DEEPEVAL_CACHE_FOLDER") != cache:
        raise RecoveryAbort(
            "DEEPEVAL_CACHE_FOLDER is not the recovery cache. "
            "Refusing to import DeepEval."
        )
    if os.environ.get("DEEPEVAL_DISABLE_LEGACY_KEYFILE") != "1":
        raise RecoveryAbort(
            "DEEPEVAL_DISABLE_LEGACY_KEYFILE is not set. "
            "Refusing to import DeepEval."
        )
    if not RECOVERY_CACHE.is_dir():
        raise RecoveryAbort(
            "Recovery cache directory does not exist. "
            "Refusing to import DeepEval."
        )
    assert_outside_source(RECOVERY_CACHE, "Recovery cache")
    eval_dir = Path(__file__).resolve().parent
    if str(eval_dir) not in sys.path:
        sys.path.insert(0, str(eval_dir))
    from dataset import dataset
    from deepeval import evaluate
    from deepeval.evaluate import AsyncConfig, CacheConfig, DisplayConfig
    from deepeval.metrics import (
        ArgumentCorrectnessMetric,
        GEval,
        ToolCorrectnessMetric,
    )
    from deepeval.test_case import (
        LLMTestCase,
        SingleTurnParams,
        ToolCall,
        ToolCallParams,
    )
    from model import eval_model

    return {
        "dataset": dataset,
        "evaluate": evaluate,
        "AsyncConfig": AsyncConfig,
        "CacheConfig": CacheConfig,
        "DisplayConfig": DisplayConfig,
        "ArgumentCorrectnessMetric": ArgumentCorrectnessMetric,
        "GEval": GEval,
        "ToolCorrectnessMetric": ToolCorrectnessMetric,
        "LLMTestCase": LLMTestCase,
        "SingleTurnParams": SingleTurnParams,
        "ToolCall": ToolCall,
        "ToolCallParams": ToolCallParams,
        "eval_model": eval_model,
    }


def match_goldens(prepared: list[dict], dataset) -> dict:
    goldens = list(dataset.goldens)
    if len(goldens) != EXPECTED_CASES:
        raise RecoveryAbort(
            f"dataset.py has {len(goldens)} goldens. "
            f"Recovery requires exactly {EXPECTED_CASES}."
        )
    by_input = {}
    problems = []
    for index, golden in enumerate(goldens, start=1):
        golden_input = getattr(golden, "input", None)
        if not isinstance(golden_input, str) or not golden_input.strip():
            problems.append(f"golden {index} has no input.")
            continue
        if golden_input in by_input:
            problems.append(f"golden {index} repeats an input.")
            continue
        expected_output = getattr(golden, "expected_output", None)
        expected_tools = getattr(golden, "expected_tools", None)
        if not isinstance(expected_output, str) or not expected_output.strip():
            problems.append(f"golden {index} has no expected answer.")
        if not isinstance(expected_tools, list):
            problems.append(f"golden {index} has no expected tool list.")
        by_input[golden_input] = golden
    missing = [
        case["input"] for case in prepared if case["input"] not in by_input
    ]
    for saved_input in missing:
        problems.append(f"No golden matches saved input: {saved_input}")
    extra = [
        golden_input
        for golden_input in by_input
        if golden_input not in {case["input"] for case in prepared}
    ]
    for golden_input in extra:
        problems.append(f"No saved case matches golden input: {golden_input}")
    if len(prepared) != len(by_input):
        problems.append(
            "Saved cases and goldens are not a one-to-one input match."
        )
    if problems:
        raise RecoveryAbort(
            "Case matching failed:\n"
            + "\n".join(f"- {problem}" for problem in problems)
        )
    return by_input


def build_test_cases(prepared: list[dict], goldens_by_input: dict, modules):
    tool_call_cls = modules["ToolCall"]
    test_case_cls = modules["LLMTestCase"]
    test_cases = []
    audit = []
    for case in prepared:
        golden = goldens_by_input[case["input"]]
        tools_called = [
            tool_call_cls(
                name=tool["name"],
                input_parameters=tool["input_parameters"],
            )
            for tool in case["tools_called"]
        ]
        test_cases.append(
            test_case_cls(
                name=case["name"],
                input=case["input"],
                actual_output=case["actual_output"],
                expected_output=golden.expected_output,
                tools_called=tools_called,
                expected_tools=list(golden.expected_tools),
            )
        )
        audit.append(
            {
                "order": case["order"],
                "name": case["name"],
                "input": case["input"],
                "actual_output": case["actual_output"],
                "actual_output_source": (
                    "last non-empty assistant content in trace.llmSpans"
                ),
                "expected_output": golden.expected_output,
                "tools_called": case["tools_called"],
                "expected_tools": [
                    {
                        "name": tool.name,
                        "input_parameters": tool.input_parameters or {},
                    }
                    for tool in golden.expected_tools
                ],
            }
        )
    if len(test_cases) != EXPECTED_CASES:
        raise RecoveryAbort(
            f"Reconstructed {len(test_cases)} test cases instead of "
            f"{EXPECTED_CASES}."
        )
    return test_cases, audit


def build_metrics(modules) -> list:
    eval_model = modules["eval_model"]
    return [
        modules["ArgumentCorrectnessMetric"](
            threshold=0.8,
            model=eval_model,
            include_reason=True,
            async_mode=False,
        ),
        modules["ToolCorrectnessMetric"](
            threshold=0.9,
            model=eval_model,
            include_reason=True,
            evaluation_params=[modules["ToolCallParams"].INPUT_PARAMETERS],
        ),
        modules["GEval"](
            name="Answer Correctness",
            evaluation_params=[
                modules["SingleTurnParams"].INPUT,
                modules["SingleTurnParams"].ACTUAL_OUTPUT,
                modules["SingleTurnParams"].EXPECTED_OUTPUT,
            ],
            evaluation_steps=[
                "Compare actual and expected answers for logical equivalence.",
                "Check refund eligibility, requested items, and amounts.",
                "Accept different wording when the decision is equivalent.",
            ],
            threshold=0.8,
            model=eval_model,
            verbose_mode=True,
        ),
    ]


def metric_row(metric_data) -> dict:
    return {
        "name": metric_data.name,
        "threshold": metric_data.threshold,
        "score": metric_data.score,
        "success": metric_data.success,
        "error": metric_data.error,
        "reason": metric_data.reason,
        "evaluation_model": metric_data.evaluation_model,
    }


def collect_results(evaluation_result, audit: list[dict]) -> list[dict]:
    test_results = list(getattr(evaluation_result, "test_results", []) or [])
    by_input = {}
    for result in test_results:
        result_input = getattr(result, "input", None)
        metrics = [
            metric_row(metric)
            for metric in (getattr(result, "metrics_data", None) or [])
        ]
        by_input.setdefault(result_input, []).append(
            {
                "success": getattr(result, "success", None),
                "metrics": metrics,
            }
        )
    rows = []
    for case in audit:
        matches = by_input.get(case["input"], [])
        if len(matches) != 1:
            rows.append(
                {
                    **case,
                    "case_success": None,
                    "metrics": [],
                    "result_error": (
                        f"Expected one DeepEval result for this input, "
                        f"found {len(matches)}."
                    ),
                }
            )
            continue
        match = matches[0]
        rows.append(
            {
                **case,
                "case_success": match["success"],
                "metrics": match["metrics"],
                "result_error": None,
            }
        )
    return rows


def results_are_complete(rows: list[dict]) -> bool:
    if len(rows) != EXPECTED_CASES:
        return False
    for row in rows:
        if row.get("result_error"):
            return False
        metrics = row.get("metrics") or []
        if len(metrics) != 3:
            return False
        names = {metric["name"] for metric in metrics}
        if names != EXPECTED_RESULT_NAMES:
            return False
        for metric in metrics:
            if metric["error"] or metric["score"] is None:
                return False
            if metric["success"] is None:
                return False
    return True


def aggregate_metrics(rows: list[dict]) -> list[dict]:
    grouped = {name: [] for name in EXPECTED_RESULT_NAMES}
    for row in rows:
        for metric in row["metrics"]:
            grouped.setdefault(metric["name"], []).append(metric)
    summary = []
    for name in (
        "Argument Correctness",
        "Tool Correctness",
        "Answer Correctness [GEval]",
    ):
        metrics = grouped.get(name, [])
        scores = [
            metric["score"]
            for metric in metrics
            if isinstance(metric["score"], (int, float))
        ]
        passed = sum(1 for metric in metrics if metric["success"] is True)
        failed = sum(1 for metric in metrics if metric["success"] is False)
        summary.append(
            {
                "name": name,
                "count": len(metrics),
                "average": (sum(scores) / len(scores)) if scores else None,
                "passed": passed,
                "failed": failed,
            }
        )
    return summary


def print_summary(rows: list[dict], aggregates: list[dict]) -> None:
    print("\nStage 2 metric results for the saved traces")
    print("Answer Correctness used the saved assistant prose.")
    for row in rows:
        print(f"\n[{row['order']}] {row['input']}")
        for metric in row["metrics"]:
            status = "PASS" if metric["success"] else "FAIL"
            score = metric["score"]
            score_text = f"{score:.4f}" if isinstance(score, (int, float)) else "none"
            print(
                f"  {metric['name']}: score={score_text} "
                f"threshold={metric['threshold']} {status}"
            )
    print("\nMetric totals")
    for metric in aggregates:
        average = metric["average"]
        average_text = (
            f"{average:.4f}" if isinstance(average, (int, float)) else "none"
        )
        print(
            f"  {metric['name']}: average={average_text} "
            f"passed={metric['passed']} failed={metric['failed']} "
            f"count={metric['count']}"
        )


def base_report(source_hash: str, reused_saved_traces: bool) -> dict:
    return {
        "complete": False,
        "source_artifact": {
            "filename": SOURCE_PATH.name,
            "path": str(SOURCE_PATH),
            "timestamp": file_timestamp(SOURCE_PATH)
            if SOURCE_PATH.is_file()
            else None,
            "sha256": source_hash,
        },
        "preservation_copy": str(PRESERVE_PATH),
        "recovery_timestamp": local_timestamp(),
        "reused_saved_traces": reused_saved_traces,
        "agent_executed": False,
        "format_answer_called": False,
        "answer_correctness_actual_output": (
            "Saved final assistant prose from trace.llmSpans. "
            "The formatted Answer.answer produced by format_answer was not "
            "stored and was not recomputed."
        ),
        "metric_configurations": metric_configurations(),
        "cache_directory": str(RECOVERY_CACHE.resolve()),
        "cases": [],
        "aggregates": [],
        "error": None,
    }


def write_report(report: dict) -> None:
    assert_outside_source(REPORT_PATH, "Recovery report")
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def write_failure_report(
    message: str,
    source_hash: str | None = None,
    reused_saved_traces: bool = False,
) -> None:
    report = base_report(source_hash or "", reused_saved_traces)
    report["complete"] = False
    report["error"] = message
    try:
        write_report(report)
    except OSError as exc:
        print(f"Could not write the failure report: {exc}", file=sys.stderr)
        return
    print(f"Incomplete recovery report: {REPORT_PATH}", file=sys.stderr)


def run_evaluation(test_cases, modules):
    metrics = build_metrics(modules)
    if len(metrics) != 3:
        raise RecoveryAbort(
            f"Recovery configured {len(metrics)} metrics instead of 3."
        )
    return modules["evaluate"](
        test_cases=test_cases,
        metrics=metrics,
        async_config=modules["AsyncConfig"](run_async=False),
        cache_config=modules["CacheConfig"](
            use_cache=False,
            write_cache=False,
        ),
        display_config=modules["DisplayConfig"](inspect_after_run=False),
    )


def main() -> int:
    source_hash = None
    reused_saved_traces = False
    try:
        if _resolved_is_source(RECOVERY_CACHE) or _resolved_is_source(REPORT_PATH):
            raise RecoveryAbort(
                "Recovery output is configured inside the Stage 1 directory."
            )
        if not SOURCE_PATH.is_file():
            raise RecoveryAbort(f"Stage 1 artifact is missing: {SOURCE_PATH}")
        source_bytes = read_bytes(SOURCE_PATH)
        source_hash = require_preservation_copy(source_bytes)
        try:
            payload = json.loads(source_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RecoveryAbort(f"Stage 1 artifact is not valid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise RecoveryAbort("Stage 1 artifact is not a JSON object.")
        prepared = load_saved_cases(payload)
        modules = import_evaluation_modules()
        goldens = match_goldens(prepared, modules["dataset"])
        test_cases, audit = build_test_cases(prepared, goldens, modules)
        reused_saved_traces = True
        print(
            "Scoring 3 metrics for 7 saved traces. "
            f"Cache: {RECOVERY_CACHE.resolve()}"
        )
        print(f"Stage 1 artifact is read-only: {SOURCE_PATH}")
        evaluation_result = run_evaluation(test_cases, modules)
        rows = collect_results(evaluation_result, audit)
        complete = results_are_complete(rows)
        aggregates = aggregate_metrics(rows) if complete else []
        report = base_report(source_hash, reused_saved_traces)
        report["complete"] = complete
        report["cases"] = rows
        report["aggregates"] = aggregates
        if not complete:
            report["error"] = (
                "DeepEval did not return a score for every metric on all "
                "7 cases. This is not a complete Stage 2 recovery."
            )
            write_report(report)
            print(
                "\nIncomplete Stage 2 recovery. "
                "Not a seven-case result.",
                file=sys.stderr,
            )
            print(f"Report: {REPORT_PATH}", file=sys.stderr)
            return 1
        write_report(report)
        print_summary(rows, aggregates)
        print(f"\nRecovery report: {REPORT_PATH}")
        print("The Stage 1 artifact was not modified.")
        return 0
    except RecoveryAbort as exc:
        print(f"Stage 2 recovery aborted: {exc}", file=sys.stderr)
        write_failure_report(str(exc), source_hash, reused_saved_traces)
        return 1
    except Exception as exc:
        print(
            "Stage 2 recovery failed before a complete seven-case result "
            f"was produced: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        failure = base_report(source_hash or "", reused_saved_traces)
        failure["error"] = f"{type(exc).__name__}: {exc}"
        failure["traceback"] = traceback.format_exc()
        try:
            write_report(failure)
            print(f"Incomplete recovery report: {REPORT_PATH}", file=sys.stderr)
        except OSError as write_exc:
            print(
                f"Could not write the failure report: {write_exc}",
                file=sys.stderr,
            )
        return 1


if __name__ == "__main__":
    sys.exit(main())
