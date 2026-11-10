"""Read validated runs. This module does not save runs or call a model."""

from __future__ import annotations

import sys
from pathlib import Path

from app.core.config import EVALUATIONS_ROOT
from app.core.errors import ApiError

if str(EVALUATIONS_ROOT) not in sys.path:
    sys.path.insert(0, str(EVALUATIONS_ROOT))

from run_store import (  # noqa: E402
    get_run,
    list_runs,
    InvalidRunId,
    InvalidRunRecord,
    RunNotFound,
    RunStoreError,
    UnsupportedSchema,
)


def fetch_summaries(root: Path) -> list[dict]:
    try:
        return list_runs(root)
    except RunStoreError as exc:
        raise ApiError(500, "run_store_error", str(exc)) from exc


def fetch_run(root: Path, run_id: str) -> dict:
    try:
        return get_run(run_id, root)
    except RunNotFound as exc:
        raise ApiError(404, "run_not_found", str(exc)) from exc
    except InvalidRunId as exc:
        raise ApiError(400, "invalid_run_id", str(exc)) from exc
    except (InvalidRunRecord, UnsupportedSchema) as exc:
        raise ApiError(422, "invalid_run_record", str(exc)) from exc
    except RunStoreError as exc:
        raise ApiError(500, "run_store_error", str(exc)) from exc


def fetch_case(root: Path, run_id: str, ordinal: int) -> dict:
    run = fetch_run(root, run_id)
    for case in run["cases"]:
        if case["ordinal"] == ordinal:
            return {"run_id": run["run_id"], "case": case}
    raise ApiError(404, "case_not_found", f"case ordinal is not in this run: {ordinal}")
