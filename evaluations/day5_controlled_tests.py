"""Local Day 5 checks for the confirmed evaluator issues.

These tests build ToolCall objects from the saved Day 4 recovery report
and from small synthetic cases. They do not call the refund agent, Groq,
NVIDIA, or any other model. A stub judge raises if a test that should stay
off the judge path calls one, and returns a fixed object only for the
available-tools contrast.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CACHE = PROJECT_ROOT / "recovery" / "day5_controlled_cache"
SOURCE = PROJECT_ROOT / ".deepeval" / ".latest_run_full.json"
PRESERVE = PROJECT_ROOT / "stage1_preserved" / ".latest_run_full.json"
REPORT = PROJECT_ROOT / "recovery" / "stage2" / "recovery_report.json"
EXPECTED_SOURCE_SHA256 = (
    "df0579a6fe4a7b9451646f70cd69feba13be9e890dab4393966e2c0536606568"
)

os.environ["DEEPEVAL_CACHE_FOLDER"] = str(CACHE.resolve())
os.environ["DEEPEVAL_DISABLE_LEGACY_KEYFILE"] = "1"
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"
CACHE.mkdir(parents=True, exist_ok=True)

from deepeval.metrics.argument_correctness.argument_correctness import (  # noqa: E402
    ArgumentCorrectnessMetric,
)
from deepeval.metrics.tool_correctness.tool_correctness import (  # noqa: E402
    ToolCorrectnessMetric,
)
from deepeval.models.base_model import DeepEvalBaseLLM  # noqa: E402
from deepeval.test_case import LLMTestCase, ToolCall, ToolCallParams  # noqa: E402
from deepeval.test_case.llm_test_case import SingleTurnParams  # noqa: E402


class StubJudge(DeepEvalBaseLLM):
    """Stand-in judge. It records calls and never opens a network client."""

    calls = 0
    last_prompt = ""

    def load_model(self):
        return object()

    def generate(self, prompt, schema=None, **kwargs):
        type(self).calls += 1
        type(self).last_prompt = str(prompt)
        if schema is None:
            raise AssertionError("Stub judge received a call without a schema.")
        return schema(
            score=0.25,
            reason="stub selection: the catalog reached the judge interface",
        )

    async def a_generate(self, *args, **kwargs):
        raise AssertionError("Async judge path was called.")

    def get_model_name(self):
        return "stub-no-api"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_report() -> dict:
    return json.loads(REPORT.read_text(encoding="utf-8"))


def saved_case(report: dict, order: int) -> dict:
    for case in report["cases"]:
        if case["order"] == order:
            return case
    raise AssertionError(f"Saved case {order} is missing.")


def as_tool(raw: dict) -> ToolCall:
    return ToolCall(name=raw["name"], input_parameters=dict(raw["input_parameters"]))


def tool_metric() -> ToolCorrectnessMetric:
    return ToolCorrectnessMetric(
        threshold=0.9,
        model=StubJudge(),
        include_reason=True,
        async_mode=False,
        eval_mode="llm",
        evaluation_params=[ToolCallParams.INPUT_PARAMETERS],
    )


def score_tools(called: list[ToolCall], expected: list[ToolCall], *, available=None):
    metric = tool_metric()
    if available is not None:
        metric.available_tools = available
    case = LLMTestCase(
        input="controlled local case",
        actual_output="not read by Tool Correctness",
        tools_called=called,
        expected_tools=expected,
    )
    before = StubJudge.calls
    score = metric.measure(case)
    return metric, score, StubJudge.calls - before


def argument_prompt(user_input: str, called: list[ToolCall]) -> str:
    metric = ArgumentCorrectnessMetric(
        threshold=0.8,
        model=StubJudge(),
        include_reason=True,
        async_mode=False,
        eval_mode="llm",
    )
    return metric._get_prompt(
        "generate_verdicts",
        input=user_input,
        stringified_tools_called=called,
        multimodal=False,
    )


def tool_section(prompt: str) -> str:
    marker = "Tool Calls:"
    if marker not in prompt:
        raise AssertionError("Verdict prompt has no Tool Calls section.")
    return prompt.split(marker, 1)[1]


def test_empty_arguments(report: dict) -> None:
    case = saved_case(report, 1)
    saved_date = next(
        tool for tool in case["tools_called"] if tool["name"] == "get_today_date"
    )
    assert saved_date["input_parameters"] == {}
    date_call = as_tool(saved_date)
    history = as_tool(case["tools_called"][0])
    rendered = repr(date_call)
    assert date_call.input_parameters == {}
    assert "get_today_date" in rendered
    assert "input_parameters" not in rendered
    assert "input_parameters" in repr(history)
    prompt = argument_prompt(case["input"], [history, date_call])
    shown = tool_section(prompt)
    assert "No input parameter provided" in prompt
    assert "get_today_date" in shown
    date_block = shown.split("get_today_date", 1)[1]
    assert "input_parameters" not in date_block
    assert StubJudge.calls == 0
    print("PASS 1 empty arguments: repr omits {} and the verdict prompt never sees it")


def test_partial_mismatch(report: dict) -> None:
    case = saved_case(report, 1)
    called = [as_tool(tool) for tool in case["tools_called"]]
    expected = [as_tool(tool) for tool in case["expected_tools"]]
    metric, score, judge_calls = score_tools(called, expected)
    assert judge_calls == 0
    assert score == 0.875
    assert metric.success is False
    reason = metric.reason
    assert "Incomplete tool usage" in reason
    assert "missing tools" in reason
    assert '"refund_amount": 30' in reason
    assert (
        "called ['get_user_purchase_history', 'get_today_date', "
        "'calculate_right_refund', 'issue_refund_ticket']"
        in reason
    )
    saved_score = next(
        item["score"]
        for item in case["metrics"]
        if item["name"] == "Tool Correctness"
    )
    assert saved_score == 0.875
    print("PASS 2 partial mismatch: Case 1 scores 0.875 and calls the $30 ticket missing")
    print("  reason:", " ".join(reason.split()))


def test_missing_expected_tool(report: dict) -> None:
    case = saved_case(report, 6)
    called = [as_tool(tool) for tool in case["tools_called"]]
    expected = [as_tool(tool) for tool in case["expected_tools"]]
    called_names = [tool.name for tool in called]
    assert called_names == ["get_user_purchase_history", "get_today_date"]
    metric, score, judge_calls = score_tools(called, expected)
    assert judge_calls == 0
    assert score == 0.5
    assert metric.success is False
    assert "calculate_right_refund" in metric.reason
    assert "issue_refund_ticket" in metric.reason
    assert (
        "called ['get_user_purchase_history', 'get_today_date']" in metric.reason
    )
    saved_score = next(
        item["score"]
        for item in case["metrics"]
        if item["name"] == "Tool Correctness"
    )
    assert saved_score == 0.5
    print("PASS 3 missing tool: Case 6 scores 0.50 and the absent calls are missing")
    print("  reason:", " ".join(metric.reason.split()))


def test_wrong_argument() -> None:
    called = [
        ToolCall(
            name="get_user_purchase_history",
            input_parameters={"user": "user999"},
        )
    ]
    expected = [
        ToolCall(
            name="get_user_purchase_history",
            input_parameters={"user": "user123"},
        )
    ]
    metric, score, judge_calls = score_tools(called, expected)
    assert judge_calls == 0
    assert score == 0.0
    assert metric.success is False
    assert '"user": "user123"' in metric.reason
    assert "called ['get_user_purchase_history']" in metric.reason
    assert "missing tools" in metric.reason
    print("PASS 4 wrong argument: same tool name scores 0.0 and is reported missing")
    print("  reason:", " ".join(metric.reason.split()))


def test_available_tools_catalog() -> None:
    called = [
        ToolCall(
            name="get_user_purchase_history",
            input_parameters={"user": "user123"},
        )
    ]
    expected = [
        ToolCall(
            name="get_user_purchase_history",
            input_parameters={"user": "user123"},
        )
    ]
    metric, score, judge_calls = score_tools(called, expected)
    assert judge_calls == 0
    assert score == 1.0
    assert metric.success is True
    assert "All expected tools" in metric.reason
    assert (
        "No available tools were provided to assess tool selection criteria"
        in metric.reason
    )

    catalog = [
        ToolCall(
            name="get_user_purchase_history",
            description="Look up purchases for one username.",
            input_parameters={"user": "string"},
        )
    ]
    selected, selected_score, selected_calls = score_tools(
        called, expected, available=catalog
    )
    assert selected_calls == 1
    assert selected_score == 0.25
    assert "All expected tools" in selected.reason
    assert "stub selection: the catalog reached the judge interface" in selected.reason
    assert (
        "No available tools were provided to assess tool selection criteria"
        not in selected.reason
    )
    assert "Look up purchases for one username." in StubJudge.last_prompt
    print("PASS 5 catalog: fallback is local; a supplied catalog uses the stub judge")
    print("  fallback score:", score)
    print("  fallback reason:", " ".join(metric.reason.split()))
    print("  catalog score:", selected_score)
    print("  catalog reason:", " ".join(selected.reason.split()))


def test_business_outcome_is_invisible(report: dict) -> None:
    case = saved_case(report, 4)
    saved_tool = case["tools_called"][0]
    assert saved_tool["name"] == "get_user_purchase_history"
    assert "output" not in saved_tool
    called = as_tool(saved_tool)
    assert called.output is None
    hidden = repr(called)
    assert "there was no username found" not in hidden
    visible = ToolCall(
        name=saved_tool["name"],
        input_parameters=dict(saved_tool["input_parameters"]),
        output={"status": "there was no username found"},
    )
    assert "there was no username found" in repr(visible)
    assert repr(called) != repr(visible)

    prompt = argument_prompt(case["input"], [called])
    assert case["expected_output"] not in prompt
    assert "there was no username found" not in prompt
    metric = ArgumentCorrectnessMetric(
        threshold=0.8,
        model=StubJudge(),
        include_reason=True,
        async_mode=False,
        eval_mode="llm",
    )
    parameters = inspect.signature(metric._generate_verdicts).parameters
    assert list(parameters) == ["input", "tools_called", "multimodal"]
    assert metric._required_params == [
        SingleTurnParams.INPUT,
        SingleTurnParams.TOOLS_CALLED,
    ]
    amount_case = saved_case(report, 1)
    amount_prompt = argument_prompt(
        amount_case["input"],
        [as_tool(tool) for tool in amount_case["tools_called"]],
    )
    assert amount_case["expected_output"] not in amount_prompt
    assert '"refund_amount": 23' in tool_section(amount_prompt)
    assert '"refund_amount": 30' not in tool_section(amount_prompt)
    print("PASS 6 business outcome: argument evidence omits tool output and the expected refund")


def main() -> None:
    before = {
        "source": sha256(SOURCE),
        "preserve": sha256(PRESERVE),
        "report": sha256(REPORT),
    }
    assert before["source"] == EXPECTED_SOURCE_SHA256
    assert before["preserve"] == before["source"]
    report = load_report()
    calls_before = StubJudge.calls
    test_empty_arguments(report)
    test_partial_mismatch(report)
    test_missing_expected_tool(report)
    test_wrong_argument()
    test_available_tools_catalog()
    test_business_outcome_is_invisible(report)
    after = {
        "source": sha256(SOURCE),
        "preserve": sha256(PRESERVE),
        "report": sha256(REPORT),
    }
    assert after == before
    print(f"Stub judge calls: {StubJudge.calls - calls_before}")
    print("Artifact SHA-256 unchanged:", before["source"])
    print("ALL LOCAL TESTS PASSED")


if __name__ == "__main__":
    main()
