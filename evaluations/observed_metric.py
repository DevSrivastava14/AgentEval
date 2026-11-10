"""Snapshot wrapper around one DeepEval metric.

BaseMetric defines class defaults for threshold, score, success, error, and
reason, plus a ``__name__`` property. Instance ``__getattr__`` never runs for
those names, so reads have to be delegated explicitly.
"""

from __future__ import annotations

from deepeval.metrics.base_metric import BaseMetric

try:
    from .eval_persistence import metric_verdict, stage2_progress_rows
except ImportError:
    from eval_persistence import metric_verdict, stage2_progress_rows


class _ObservedMetric(BaseMetric):
    """Remember each successful measure. A raise keeps that point and no score."""

    _LOCAL_ATTRIBUTES = frozenset(
        {"_inner", "snapshots", "failed_at", "failure", "measure"}
    )

    def __init__(self, inner):
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "snapshots", [])
        object.__setattr__(self, "failed_at", None)
        object.__setattr__(self, "failure", None)

    def __getattribute__(self, name):
        if name in _ObservedMetric._LOCAL_ATTRIBUTES or (
            name.startswith("__") and name.endswith("__") and name != "__name__"
        ):
            return object.__getattribute__(self, name)
        inner = object.__getattribute__(self, "_inner")
        return getattr(inner, name)

    def __setattr__(self, name, value):
        if name in _ObservedMetric._LOCAL_ATTRIBUTES:
            object.__setattr__(self, name, value)
            return
        setattr(self._inner, name, value)

    def measure(self, *args, **kwargs):
        try:
            measured = self._inner.measure(*args, **kwargs)
        except Exception as exc:
            self.failed_at = len(self.snapshots)
            self.failure = exc
            raise
        snapshot = metric_verdict(self._inner)
        configured_name = self._inner.__name__
        if isinstance(configured_name, str) and configured_name:
            snapshot["name"] = configured_name
        self.snapshots.append(snapshot)
        return measured


def _failed_metric_verdict(metric: _ObservedMetric) -> dict:
    exc = metric.failure
    message = str(exc).strip() if exc is not None else ""
    if not message and exc is not None:
        message = type(exc).__name__
    if not message:
        message = "judge metric failed"
    return {
        "name": metric._inner.__name__,
        "threshold": metric._inner.threshold,
        "success": None,
        "score": None,
        "reason": None,
        "evaluation_model": None,
        "error": message,
    }


def _stage2_progress(observed: list[_ObservedMetric], case_count: int) -> list[list[dict]]:
    return stage2_progress_rows(
        [
            {
                "snapshots": metric.snapshots,
                "failed_at": metric.failed_at,
                "error_verdict": _failed_metric_verdict(metric),
            }
            for metric in observed
        ],
        case_count,
    )
