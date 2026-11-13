"""Keep agent and evaluator model calls one at a time.

DeepEval's `evaluate()` uses `execute_test_cases` only when `run_async` is
false, and that function sets every metric's `async_mode` to false before
measuring. The async executor `a_execute_test_cases` gathers tasks and is
not used. The stage-1 iterator uses `execute_agentic_test_cases_from_loop`
on the same false flag. Metric `measure()` calls `a_measure()` only when
`async_mode` is still true, so every metric is locked false before either
stage starts.
"""

from __future__ import annotations


class SequentialExecutionRequired(RuntimeError):
    """The runner was asked to evaluate more than one model call at a time."""


class OverlappingLLMCall(RuntimeError):
    """A second model call started before the active call finished."""


class LLMCallGate:
    """Allow one model call to be inside `call` at a time."""

    def __init__(self) -> None:
        self.active = False
        self.events: list[tuple[str, str]] = []

    def call(self, kind: str, fn):
        if self.active:
            raise OverlappingLLMCall(
                f"{kind} started while another LLM call is active"
            )
        self.active = True
        self.events.append((kind, "start"))
        try:
            return fn()
        finally:
            self.events.append((kind, "end"))
            self.active = False


def lock_metrics_synchronous(metrics) -> list:
    """Force the sync `measure` path. This does not change the metric model."""
    locked = []
    for metric in metrics:
        if not hasattr(metric, "async_mode"):
            raise SequentialExecutionRequired(
                "metric has no async_mode switch"
            )
        metric.async_mode = False
        locked.append(metric)
    return locked


def drive_case(gate, invoke_agent, answer_turn):
    """Run one case's agent call, then its answer turn, on this thread.

    The answer turn may call the formatter model. It starts only after the
    agent call has returned. Stage 1 metrics are not called here. The
    synchronous iterator runs them after this function returns.
    """
    response = gate.call("agent", invoke_agent)
    answer = answer_turn(response)
    return response, answer


def drive_stage2(gate, evaluate):
    """Run stage 2 as one synchronous evaluator call."""
    return gate.call("judge", evaluate)


def require_synchronous_runner(run_async: bool) -> str:
    """Name the executor a false `run_async` flag selects."""
    if run_async is not False:
        raise SequentialExecutionRequired(
            "async evaluation is disabled; aevaluate and concurrent "
            "metric tasks are not used"
        )
    return "execute_test_cases"


# DeepEval's default outer budget is 180 seconds for one synchronous test
# case, and that budget wraps every metric of the case. The OpenAI client
# timeout is the same 180 seconds, but it bounds one HTTP call. Seven
# sequential metrics do not fit in one 180-second case budget.
PER_METRIC_TIMEOUT_SECONDS = 180.0
_TASK_TIMEOUT_ENV = "DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE"
_ATTEMPT_TIMEOUT_ENV = "DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE"


def case_timeout_seconds(metric_count: int) -> float:
    """Return a finite case budget of 180 seconds per synchronous metric."""
    if isinstance(metric_count, bool) or not isinstance(metric_count, int):
        raise ValueError("metric_count must be a positive integer")
    if metric_count < 1:
        raise ValueError("metric_count must be a positive integer")
    seconds = PER_METRIC_TIMEOUT_SECONDS * metric_count
    if seconds <= 0 or seconds == float("inf"):
        raise ValueError("case timeout must be finite")
    return seconds


def _explicit_timeout(name: str) -> float | None:
    import os

    raw = os.environ.get(name)
    if raw is None:
        return None
    text = raw.strip()
    if text == "" or text.lower() in {"none", "null"}:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    if value <= 0:
        return None
    return value


def apply_synchronous_case_timeout(metric_count: int) -> float:
    """Give one synchronous case enough time for each metric.

    An explicit ``DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE`` is left as
    DeepEval configured it. Otherwise the case budget is 180 seconds times
    the number of metrics in this call. The current per-attempt timeout is
    pinned first, so the larger case budget does not lengthen one provider
    attempt. ``DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE`` is also left
    unchanged when the environment sets it.
    """
    from deepeval.config.settings import get_settings

    settings = get_settings()
    if _explicit_timeout(_TASK_TIMEOUT_ENV) is not None:
        return float(settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS)

    seconds = case_timeout_seconds(metric_count)
    if _explicit_timeout(_ATTEMPT_TIMEOUT_ENV) is None:
        settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE = float(
            settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS
        )
    settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE = seconds
    return float(settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS)
