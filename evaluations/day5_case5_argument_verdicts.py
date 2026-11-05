"""Ask Argument Correctness for verdicts on saved Case 5 only.

This runs one live judge measurement. It does not call the refund agent,
Groq, or format_answer. It reads the Day 4 Stage 1 trace and writes a new
file under recovery/day5/. It does not import recover_stage2.py, because
that module points DeepEval's cache at the Day 4 recovery directory.

Run from the repository root, in a fresh process:

    $env:DEEPEVAL_TELEMETRY_OPT_OUT = "1"
    $env:DEEPEVAL_DISABLE_LEGACY_KEYFILE = "1"
    $env:DEEPEVAL_CACHE_FOLDER = "...\\recovery\\day5\\deepeval_cache"
    .\\.venv\\Scripts\\python.exe .\\evaluations\\day5_case5_argument_verdicts.py

NVIDIA_API_KEY is read from the repository .env. GROQ_API_KEY is not used.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT_ROOT / ".deepeval" / ".latest_run_full.json"
PRESERVE_PATH = PROJECT_ROOT / "stage1_preserved" / ".latest_run_full.json"
DAY5_ROOT = PROJECT_ROOT / "recovery" / "day5"
CACHE = DAY5_ROOT / "deepeval_cache"
OUTPUT_PATH = DAY5_ROOT / "case5_argument_verdicts.json"
EXPECTED_SOURCE_SHA256 = (
    "df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568"
)
CASE_NUMBER = 5
CASE_INPUT = "I am user126, I would like a refund for the water_bottle"
EXPECTED_CALLS = (
    ("get_user_purchase_history", {"user": "user126"}),
    ("get_today_date", {}),
)

# Bind DeepEval before importing it. The cache directory must already exist,
# or DeepEval 4.3.1 can rename the project .deepeval directory into the cache.
os.environ["DEEPEVAL_CACHE_FOLDER"] = str(CACHE.resolve())
os.environ["DEEPEVAL_DISABLE_LEGACY_KEYFILE"] = "1"
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"
CACHE.mkdir(parents=True, exist_ok=True)

if "deepeval" in sys.modules or "deepeval.constants" in sys.modules:
    raise RuntimeError(
        "DeepEval is already imported. Start a fresh Python process so the "
        "Day 5 cache is selected first."
    )

import deepeval  # noqa: E402
from deepeval.metrics import ArgumentCorrectnessMetric  # noqa: E402
from deepeval.test_case import LLMTestCase, ToolCall  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

load_dotenv(PROJECT_ROOT / ".env")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from model import eval_model  # noqa: E402


class CaseAbort(RuntimeError):
    """Stop before or after the judge call without touching Day 4 files."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_unchanged_baseline() -> str:
    if not SOURCE_PATH.is_file() or not PRESERVE_PATH.is_file():
        raise CaseAbort(
            "Stage 1 artifact or its preservation copy is missing. "
            "This runner will not recreate either file."
        )
    source_hash = sha256(SOURCE_PATH)
    preserve_hash = sha256(PRESERVE_PATH)
    if source_hash != EXPECTED_SOURCE_SHA256 or preserve_hash != source_hash:
        raise CaseAbort(
            "Stage 1 artifact does not match the Day 4 preservation hash. "
            "Refusing to judge a different trace.\n"
            f"source={source_hash}\npreserve={preserve_hash}"
        )
    return source_hash


def tool_calls_from_trace(trace: dict) -> list[dict]:
    """Same name-and-args extraction as recover_stage2.tool_calls_from_trace."""
    spans = trace.get("llmSpans")
    if not isinstance(spans, list):
        raise CaseAbort("Case 5 trace has no llmSpans list.")
    calls = []
    for span in spans:
        if not isinstance(span, dict):
            raise CaseAbort("A Case 5 llmSpan is not an object.")
        output = span.get("output")
        raw_calls = output.get("tool_calls") if isinstance(output, dict) else []
        raw_calls = raw_calls or []
        if not isinstance(raw_calls, list):
            raise CaseAbort("A Case 5 tool_calls field is not a list.")
        for call in raw_calls:
            if not isinstance(call, dict):
                raise CaseAbort("A Case 5 tool call is not an object.")
            name = call.get("name")
            arguments = call.get("args")
            if not isinstance(name, str) or not name.strip():
                raise CaseAbort("A Case 5 tool call has no name.")
            if arguments is None:
                arguments = {}
            if not isinstance(arguments, dict):
                raise CaseAbort(f"Tool call {name} has arguments that are not an object.")
            calls.append({"name": name, "input_parameters": arguments})
    return calls


def load_case5() -> dict:
    with SOURCE_PATH.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    cases = payload.get("testCases")
    if not isinstance(cases, list) or len(cases) != 7:
        raise CaseAbort("Stage 1 artifact does not contain seven test cases.")
    case = cases[CASE_NUMBER - 1]
    if not isinstance(case, dict) or case.get("input") != CASE_INPUT:
        raise CaseAbort(
            f"Test case {CASE_NUMBER} is not the saved water-bottle case."
        )
    matches = [
        index
        for index, item in enumerate(cases, start=1)
        if isinstance(item, dict) and item.get("input") == CASE_INPUT
    ]
    if matches != [CASE_NUMBER]:
        raise CaseAbort(f"Case 5 input is not unique: {matches}")
    trace = case.get("trace")
    if not isinstance(trace, dict):
        raise CaseAbort("Case 5 has no trace object.")
    calls = tool_calls_from_trace(trace)
    observed = [(call["name"], call["input_parameters"]) for call in calls]
    if observed != list(EXPECTED_CALLS):
        raise CaseAbort(
            "Case 5 tool calls are not the saved history call plus "
            f"get_today_date with no arguments: {observed}"
        )
    return {"input": case["input"], "tools_called": calls}


def judge_view(call: dict) -> dict:
    tool = ToolCall(name=call["name"], input_parameters=call["input_parameters"])
    rendered = repr(tool)
    return {
        "name": call["name"],
        "saved_input_parameters": call["input_parameters"],
        "judge_repr": rendered,
        "repr_includes_input_parameters": "input_parameters" in rendered,
    }


def verdict_text(verdict) -> str:
    value = getattr(verdict, "value", verdict)
    return str(value)


def main() -> None:
    if deepeval.__version__ != "4.3.1":
        raise CaseAbort(f"DeepEval {deepeval.__version__} is loaded. Day 4 used 4.3.1.")
    if os.environ.get("DEEPEVAL_CACHE_FOLDER") != str(CACHE.resolve()):
        raise CaseAbort("DeepEval cache is not the Day 5 directory.")
    source_hash = require_unchanged_baseline()
    saved = load_case5()
    views = [judge_view(call) for call in saved["tools_called"]]
    tools = [
        ToolCall(name=call["name"], input_parameters=call["input_parameters"])
        for call in saved["tools_called"]
    ]
    metric = ArgumentCorrectnessMetric(
        threshold=0.8,
        model=eval_model,
        include_reason=True,
        async_mode=False,
        verbose_mode=True,
    )
    test_case = LLMTestCase(input=saved["input"], tools_called=tools)
    print(
        "Calling Argument Correctness for saved Case 5 only. "
        "The refund agent will not run.",
        flush=True,
    )
    score = metric.measure(test_case)
    source_after = sha256(SOURCE_PATH)
    preserve_after = sha256(PRESERVE_PATH)
    raw_verdicts = list(metric.verdicts or [])
    verdicts = []
    for index, view in enumerate(views, start=1):
        row = {
            "index": index,
            "tool_name": view["name"],
            "saved_input_parameters": view["saved_input_parameters"],
            "judge_repr": view["judge_repr"],
            "repr_includes_input_parameters": view[
                "repr_includes_input_parameters"
            ],
            "verdict": None,
            "reason": None,
        }
        if index <= len(raw_verdicts):
            row["verdict"] = verdict_text(raw_verdicts[index - 1].verdict)
            row["reason"] = raw_verdicts[index - 1].reason
        verdicts.append(row)
    for index, verdict in enumerate(raw_verdicts[len(views) :], start=len(views) + 1):
        verdicts.append(
            {
                "index": index,
                "tool_name": None,
                "verdict": verdict_text(verdict.verdict),
                "reason": verdict.reason,
            }
        )
    artifact = {
        "complete": True,
        "case_number": CASE_NUMBER,
        "input": saved["input"],
        "agent_executed": False,
        "deepeval_version": deepeval.__version__,
        "metric": {
            "name": "Argument Correctness",
            "threshold": metric.threshold,
            "async_mode": metric.async_mode,
            "include_reason": metric.include_reason,
            "verbose_mode": metric.verbose_mode,
            "eval_mode": str(metric.eval_mode),
            "model": eval_model.get_model_name(),
        },
        "score": score,
        "success": metric.success,
        "summary_reason": metric.reason,
        "verdict_count": len(raw_verdicts),
        "tool_count": len(views),
        "verdicts": verdicts,
        "verbose_logs": metric.verbose_logs,
        "source_sha256": source_hash,
        "source_sha256_after": source_after,
        "preservation_sha256_after": preserve_after,
        "baseline_unchanged": (
            source_after == source_hash and preserve_after == source_hash
        ),
        "measured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    OUTPUT_PATH.write_text(
        json.dumps(artifact, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {OUTPUT_PATH}")
    print(f"Score: {score}  success: {metric.success}")
    for item in verdicts:
        print(
            f"  {item['index']}. {item['tool_name']}: {item['verdict']}"
            + (f" — {item['reason']}" if item.get("reason") else "")
        )
    if not artifact["baseline_unchanged"]:
        raise CaseAbort(
            "The judge finished, but the Stage 1 artifact hash changed. "
            f"Verdicts were kept at {OUTPUT_PATH}."
        )


if __name__ == "__main__":
    try:
        main()
    except CaseAbort as exc:
        print(f"Stopped: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
