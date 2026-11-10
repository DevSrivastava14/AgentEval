"""Fixed locations for the Observatory API.

The store directory is resolved from this file. Request parameters cannot
replace it.
"""

from __future__ import annotations

from pathlib import Path

# backend/app/core/config.py -> repository root
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
STORE_ROOT = REPOSITORY_ROOT / "evaluation_runs"
EVALUATIONS_ROOT = REPOSITORY_ROOT / "evaluations"


def default_store_root() -> Path:
    """The approved run directory. Callers cannot substitute another path."""
    return STORE_ROOT
