"""Deterministic dataset v1 evaluation profiles.

Quick, standard, and full are fixed selections of the existing scoring
records. This module does not add goldens, call a model, or start a run.
"""

from __future__ import annotations

PROFILE_REQUIRES_DATASET_V1 = "profile is valid only with --dataset-v1"

QUICK_RECORD_IDS = (
    "d6-01",
    "d6-09",
    "d6-12",
    "d6-17",
    "d6-20",
    "d6-22",
)
STANDARD_RECORD_IDS = (
    "legacy-03",
    "legacy-05",
    "legacy-07",
    "d6-01",
    "d6-04",
    "d6-05",
    "d6-06",
    "d6-09",
    "d6-10",
    "d6-12",
    "d6-13",
    "d6-16",
    "d6-17",
    "d6-18",
    "d6-19",
    "d6-20",
    "d6-21",
    "d6-22",
)
FULL_RECORD_IDS = (
    "legacy-03",
    "legacy-04",
    "legacy-05",
    "legacy-07",
    "d6-01",
    "d6-02",
    "d6-03",
    "d6-04",
    "d6-05",
    "d6-06",
    "d6-07",
    "d6-08",
    "d6-09",
    "d6-10",
    "d6-11",
    "d6-12",
    "d6-13",
    "d6-14",
    "d6-15",
    "d6-16",
    "d6-17",
    "d6-18",
    "d6-19",
    "d6-20",
    "d6-21",
    "d6-22",
)
PROFILE_RECORD_IDS = {
    "quick": QUICK_RECORD_IDS,
    "standard": STANDARD_RECORD_IDS,
    "full": FULL_RECORD_IDS,
}
EXCLUDED_RECORD_IDS = ("legacy-01", "legacy-02", "legacy-06")


class ProfileError(ValueError):
    """The requested profile is unknown or does not match the scoring records."""


def ensure_profile_dataset(profile: str | None, dataset_v1: bool) -> None:
    """Reject a profile flag that is not paired with dataset v1."""
    if profile is not None and not dataset_v1:
        raise ProfileError(PROFILE_REQUIRES_DATASET_V1)


def select_profile(name: str) -> list[dict]:
    """Return scoring plans for one profile, in dataset-file order."""
    if name not in PROFILE_RECORD_IDS:
        raise ProfileError(f"unknown profile {name!r}")
    if __package__:
        from .dataset_v1_plan import scoring_case_plans
    else:
        from dataset_v1_plan import scoring_case_plans

    plans = scoring_case_plans()
    file_ids = [plan["record_id"] for plan in plans]
    if tuple(file_ids) != FULL_RECORD_IDS:
        raise ProfileError("full profile does not match the scoring records in file order")
    quick = set(QUICK_RECORD_IDS)
    standard = set(STANDARD_RECORD_IDS)
    full = set(FULL_RECORD_IDS)
    if not quick <= standard <= full:
        raise ProfileError("profiles are not nested")
    if any(record_id in full for record_id in EXCLUDED_RECORD_IDS):
        raise ProfileError("a profile includes a non-scoring record")
    chosen = PROFILE_RECORD_IDS[name]
    file_order = [record_id for record_id in file_ids if record_id in set(chosen)]
    if file_order != list(chosen):
        raise ProfileError(f"{name} profile is not in dataset-file order")
    by_id = {plan["record_id"]: plan for plan in plans}
    return [by_id[record_id] for record_id in chosen]
