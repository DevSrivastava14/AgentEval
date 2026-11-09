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
