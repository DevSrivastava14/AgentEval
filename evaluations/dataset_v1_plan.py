"""Turn dataset v1 scoring records into evaluation cases.

The original seven goldens stay in `evaluations/dataset.py`. This module
does not import DeepEval or a model client, and it does not load those
goldens. Quarantined and unresolved records are omitted. Unresolved answer
criteria and open policy questions are not copied into the expected output.
"""

from __future__ import annotations

import copy

if __package__:
    from .dataset_v1 import DATASET_VERSION, load_dataset_v1, scoring_records
else:
    from dataset_v1 import DATASET_VERSION, load_dataset_v1, scoring_records

V1_DATASET_ID = "agenteval-dataset-v1"
EXCLUDED_STATUSES = frozenset({"quarantined", "unresolved"})


def scoring_case_plans(path=None) -> list[dict]:
    """Return one plan per scoring record, in file order."""
    payload = load_dataset_v1(path)
    plans = []
    for record in scoring_records(dataset=payload):
        plans.append(
            {
                "record_id": record["id"],
                "input": record["input"],
                "expected_output": render_expected_output(record),
                "expected_tools": _required_tools(record),
                "unresolved_criteria": list(record["answer_criteria"]["unresolved"]),
            }
        )
    return plans


def excluded_records(path=None) -> list[dict]:
    """Return the quarantined and unresolved records, in file order."""
    payload = load_dataset_v1(path)
    return [
        record
        for record in payload["records"]
        if record["scoring_status"] in EXCLUDED_STATUSES
    ]


def render_expected_output(record: dict) -> str:
    """Render established ground truth. Unresolved text is left out."""
    outcome = record["business_outcome"]
    criteria = record["answer_criteria"]
    amount = outcome["refund_amount"]
    lines = [
        f"record_id: {record['id']}",
        f"dataset_version: {DATASET_VERSION}",
        f"decision: {outcome['decision']}",
        f"ticket: {outcome['ticket']}",
        "refund_amount: " + ("null" if amount is None else str(amount)),
        "must_state:",
    ]
    lines.extend(f"- {item}" for item in criteria["must_state"])
    lines.append("must_not_state:")
    lines.extend(f"- {item}" for item in criteria["must_not_state"])
    return "\n".join(lines)


def _required_tools(record: dict) -> list[dict]:
    ordered = sorted(record["expected_tools"], key=lambda tool: tool["order"])
    return [
        {
            "name": tool["name"],
            "arguments": copy.deepcopy(tool["arguments"]),
        }
        for tool in ordered
    ]
