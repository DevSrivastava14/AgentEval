"""Synthetic agenteval-run-v1 documents for API tests.

These records are fixtures. They are not evaluation results, and they are
not the November 9 run.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "evaluations"))

from run_store import compute_aggregates, new_run_id, save_run  # noqa: E402

PROMPT_SHA = "ab" * 32
STARTED = "2026-11-09T12:00:00+05:30"
CAPTURED = "2026-11-09T12:10:00+05:30"


def _metric():
    return {
        "name": "Tool Correctness",
        "threshold": 0.9,
        "success": True,
        "score": 1.0,
        "reason": "synthetic fixture verdict",
        "evaluation_model": "nvidia/nemotron-3-ultra-550b-a55b",
        "error": None,
    }


def _case(ordinal: int) -> dict:
    return {
        "ordinal": ordinal,
        "record_id": None,
        "case_status": "completed",
        "input": f"synthetic refund case {ordinal}",
        "expected_output": "synthetic expected answer",
        "expected_tools": [
            {"name": "get_user_purchase_history", "arguments": {"user": "fixture"}}
        ],
        "thread_id": f"synthetic-thread-{ordinal}",
        "answer": "synthetic actual answer",
        "conversation": False,
        "error": None,
        "tool_evidence": [
            {
                "order": 0,
                "name": "get_user_purchase_history",
                "tool_call_id": "synthetic-call",
                "arguments": {"user": "fixture"},
                "content": None,
                "status": None,
                "outcome": "missing_result",
                "result_name": None,
                "result_observed": False,
                "matched": False,
            }
        ],
        "stage2_tools_called": [
            {"name": "get_user_purchase_history", "arguments": {"user": "fixture"}}
        ],
        "stage1_metrics": [],
        "stage2_metrics": [_metric()],
        "stage1_trace": None,
    }


def synthetic_run(*, created_at: str, run_id: str | None = None) -> dict:
    """A seven-case fixture with one copied stage-2 verdict and no stage 1."""
    cases = [_case(ordinal) for ordinal in range(7)]
    return {
        "schema_version": "agenteval-run-v1",
        "run_id": run_id or new_run_id(),
        "created_at": created_at,
        "status": "completed",
        "failure": None,
        "runner": {
            "entrypoint": "evaluations/eval_all.py",
            "remaining_only": True,
        },
        "agent_clock_date": "2026-11-09",
        "dataset": {
            "id": "original-seven-goldens",
            "version": None,
            "case_count": 7,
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
            "metrics": [
                {
                    "name": "Tool Correctness",
                    "threshold": 0.9,
                    "evaluation_params": ["INPUT_PARAMETERS"],
                }
            ],
        },
        "timing": {
            "started_at": STARTED,
            "finished_at": CAPTURED,
            "agent_seconds": 1.0,
            "judge_seconds": 1.0,
            "total_seconds": 2.0,
        },
        "stage1": {
            "status": "not_applicable",
            "source_sha256": None,
            "attached_ordinals": [],
            "reason": None,
            "tool_alignment": None,
        },
        "cases": cases,
        "aggregates": compute_aggregates(cases),
    }


def store_synthetic(root: Path, *, created_at: str) -> dict:
    run = synthetic_run(created_at=created_at)
    save_run(run, root)
    return run
