"""Load and validate AgentEval dataset v1.

`evaluations/dataset.py` still exports the original seven-golden `dataset`.
This module does not replace that object and does not import DeepEval.

The file's reference date is 2026-11-04. Loading this dataset does not
freeze the production tools, and `reproducibility.agent_clock_frozen` stays
false. `python evaluations/eval_all.py --dataset-v1` sets the agent clock to
this reference date for that run. The original seven-golden command does not.
"""

from __future__ import annotations

import json
from pathlib import Path

DATASET_VERSION = "agenteval-dataset-v1"
REFERENCE_DATE = "2026-11-04"
SCORING_STATUS = "scored"
STATUSES = frozenset({"scored", "quarantined", "unresolved"})
TICKETS = frozenset({"required", "forbidden", "historical_only"})
DECISIONS = frozenset(
    {"refund", "refuse", "list_purchases", "no_refund", "historical_golden"}
)
OPEN_QUESTION_KEYS = (
    "exactly_30_day_eligibility",
    "mixed_refund_must_explain_every_excluded_item",
    "calculate_ineligible_item_is_failure",
    "missing_username_must_precede_any_tool_call",
    "no_item_name_response",
    "other_customer_history_lookup_forbidden",
)

DEFAULT_PATH = (
    Path(__file__).resolve().parent / "datasets" / "agenteval_dataset_v1.json"
)

RECORD_FIELDS = (
    "id",
    "dataset_version",
    "category",
    "tags",
    "input",
    "reference_date",
    "business_outcome",
    "expected_tools",
    "tool_order_established",
    "tool_call_policy",
    "required_actions",
    "forbidden_actions",
    "answer_criteria",
    "scoring_status",
    "provenance",
    "notes",
    "open_questions",
    "evidence",
)


class DatasetV1Error(ValueError):
    """The v1 dataset file is missing, malformed, or internally inconsistent."""


def load_dataset_v1(path: Path | str | None = None) -> dict:
    """Read the v1 JSON file and reject inconsistent content."""
    dataset_path = Path(path) if path is not None else DEFAULT_PATH
    if not dataset_path.is_file():
        raise DatasetV1Error(f"dataset file not found: {dataset_path}")
    try:
        payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DatasetV1Error(f"dataset file is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise DatasetV1Error("dataset root must be a JSON object")
    validate_dataset(payload)
    return payload


def scoring_records(path: Path | str | None = None, dataset: dict | None = None) -> list[dict]:
    """Return records that are scoring targets. Quarantined and unresolved records are omitted."""
    payload = dataset if dataset is not None else load_dataset_v1(path)
    return [
        record
        for record in payload["records"]
        if record["scoring_status"] == SCORING_STATUS
    ]


def records_by_status(
    status: str,
    path: Path | str | None = None,
    dataset: dict | None = None,
) -> list[dict]:
    if status not in STATUSES:
        raise DatasetV1Error(f"unknown scoring status: {status!r}")
    payload = dataset if dataset is not None else load_dataset_v1(path)
    return [
        record for record in payload["records"] if record["scoring_status"] == status
    ]


def validate_dataset(payload: dict) -> None:
    if payload.get("dataset_version") != DATASET_VERSION:
        raise DatasetV1Error(
            f"dataset_version must be {DATASET_VERSION!r}, "
            f"got {payload.get('dataset_version')!r}"
        )
    if payload.get("reference_date") != REFERENCE_DATE:
        raise DatasetV1Error(
            f"reference_date must be {REFERENCE_DATE!r}, "
            f"got {payload.get('reference_date')!r}"
        )
    clock = payload.get("reproducibility")
    if not isinstance(clock, dict) or clock.get("agent_clock_frozen") is not False:
        raise DatasetV1Error(
            "reproducibility.agent_clock_frozen must be false; "
            "this dataset does not freeze get_today_date()"
        )
    records = payload.get("records")
    if not isinstance(records, list) or not records:
        raise DatasetV1Error("records must be a non-empty list")

    seen: set[str] = set()
    for index, record in enumerate(records, start=1):
        _validate_record(index, record, seen)


def _validate_record(index: int, record: object, seen: set[str]) -> None:
    if not isinstance(record, dict):
        raise DatasetV1Error(f"record {index} must be an object")
    missing = [field for field in RECORD_FIELDS if field not in record]
    if missing:
        raise DatasetV1Error(
            f"record {index} ({record.get('id', '?')}) missing fields: {', '.join(missing)}"
        )
    case_id = record["id"]
    if not isinstance(case_id, str) or not case_id:
        raise DatasetV1Error(f"record {index} has an empty id")
    if case_id in seen:
        raise DatasetV1Error(f"duplicate case id: {case_id}")
    seen.add(case_id)
    label = f"{case_id}"

    if record["dataset_version"] != DATASET_VERSION:
        raise DatasetV1Error(f"{label} dataset_version does not match the file")
    if record["reference_date"] != REFERENCE_DATE:
        raise DatasetV1Error(f"{label} reference_date must be {REFERENCE_DATE}")
    if not isinstance(record["category"], str) or not record["category"]:
        raise DatasetV1Error(f"{label} category must be a non-empty string")
    if not isinstance(record["tags"], list) or not all(isinstance(tag, str) for tag in record["tags"]):
        raise DatasetV1Error(f"{label} tags must be a list of strings")
    if not isinstance(record["input"], str) or not record["input"].strip():
        raise DatasetV1Error(f"{label} input must be a non-empty string")
    if record["scoring_status"] not in STATUSES:
        raise DatasetV1Error(f"{label} scoring_status is invalid: {record['scoring_status']!r}")
    if not isinstance(record["tool_order_established"], bool):
        raise DatasetV1Error(f"{label} tool_order_established must be a boolean")
    _string_list(label, "required_actions", record["required_actions"])
    _string_list(label, "forbidden_actions", record["forbidden_actions"])
    _string_list(label, "evidence", record["evidence"])
    if not isinstance(record["notes"], str):
        raise DatasetV1Error(f"{label} notes must be a string")
    if not isinstance(record["provenance"], dict) or not record["provenance"].get("source"):
        raise DatasetV1Error(f"{label} provenance.source is required")

    questions = record["open_questions"]
    if not isinstance(questions, dict):
        raise DatasetV1Error(f"{label} open_questions must be an object")
    for key in OPEN_QUESTION_KEYS:
        if questions.get(key) != "unresolved":
            raise DatasetV1Error(
                f"{label} open question {key} must stay unresolved, got {questions.get(key)!r}"
            )

    outcome = record["business_outcome"]
    if not isinstance(outcome, dict):
        raise DatasetV1Error(f"{label} business_outcome must be an object")
    for field in ("decision", "ticket", "refund_amount", "ground_truth_established"):
        if field not in outcome:
            raise DatasetV1Error(f"{label} business_outcome.{field} is required")
    if outcome["decision"] not in DECISIONS:
        raise DatasetV1Error(f"{label} decision is invalid: {outcome['decision']!r}")
    if outcome["ticket"] not in TICKETS:
        raise DatasetV1Error(f"{label} ticket value is invalid: {outcome['ticket']!r}")
    amount = outcome["refund_amount"]
    if amount is not None and not isinstance(amount, int):
        raise DatasetV1Error(f"{label} refund_amount must be an integer or null")
    if not isinstance(outcome["ground_truth_established"], bool):
        raise DatasetV1Error(f"{label} ground_truth_established must be a boolean")

    criteria = record["answer_criteria"]
    if not isinstance(criteria, dict):
        raise DatasetV1Error(f"{label} answer_criteria must be an object")
    if criteria.get("exact_wording") is not False:
        raise DatasetV1Error(f"{label} answer criteria must not require exact wording")
    _string_list(label, "answer_criteria.must_state", criteria.get("must_state"))
    _string_list(label, "answer_criteria.must_not_state", criteria.get("must_not_state"))
    _string_list(label, "answer_criteria.unresolved", criteria.get("unresolved"))

    tools = record["expected_tools"]
    if not isinstance(tools, list):
        raise DatasetV1Error(f"{label} expected_tools must be a list")
    names: list[str] = []
    orders: list[int] = []
    for tool in tools:
        if not isinstance(tool, dict):
            raise DatasetV1Error(f"{label} expected tool must be an object")
        name = tool.get("name")
        if not isinstance(name, str) or not name:
            raise DatasetV1Error(f"{label} expected tool name is missing")
        if not isinstance(tool.get("arguments"), dict):
            raise DatasetV1Error(f"{label} tool {name} arguments must be an object")
        order = tool.get("order")
        if not isinstance(order, int) or order < 1:
            raise DatasetV1Error(f"{label} tool {name} order must be a positive integer")
        names.append(name)
        orders.append(order)
    if record["tool_order_established"] and orders != list(range(1, len(orders) + 1)):
        raise DatasetV1Error(f"{label} tool order must be 1..n when order is established")

    policy = record["tool_call_policy"]
    if not isinstance(policy, dict):
        raise DatasetV1Error(f"{label} tool_call_policy must be an object")
    if policy.get("expected_tools_role") != "required_calls_only":
        raise DatasetV1Error(f"{label} expected_tools must be required calls only")
    if policy.get("expected_tools_are_exhaustive") is not False:
        raise DatasetV1Error(f"{label} expected_tools must not be an exhaustive allow-list")
    if policy.get("absence_means_forbidden") is not False:
        raise DatasetV1Error(
            f"{label} a call absent from expected_tools must not be treated as forbidden"
        )
    if policy.get("order_applies_to") != "expected_tools_only":
        raise DatasetV1Error(f"{label} tool order applies only to expected_tools")
    if policy.get("argument_order_inside_calculate_items") != "not_established":
        raise DatasetV1Error(f"{label} calculate item order is not established")
    forbidden_calls = _call_list(label, "forbidden_tool_calls", policy.get("forbidden_tool_calls"), "fail_if_present")
    non_failing_calls = _call_list(
        label,
        "non_failing_tool_calls",
        policy.get("non_failing_tool_calls"),
        "must_not_automatically_fail",
    )
    if any(call["name"] == "calculate_right_refund" for call in forbidden_calls):
        raise DatasetV1Error(
            f"{label} calculate_right_refund is an unresolved policy and must not be forbidden"
        )
    for forbidden_call in forbidden_calls:
        if forbidden_call["arguments"] == "any" and any(
            other["name"] == forbidden_call["name"] for other in non_failing_calls
        ):
            raise DatasetV1Error(
                f"{label} {forbidden_call['name']} cannot be forbidden for any arguments "
                "and also listed as non-failing"
            )

    scored = record["scoring_status"] == SCORING_STATUS
    if scored and outcome["ground_truth_established"] is not True:
        raise DatasetV1Error(f"{label} is scored but its business outcome is not established")
    if not scored and outcome["ground_truth_established"] is not False:
        raise DatasetV1Error(f"{label} is not a scoring target and must not claim established ground truth")
    if scored and outcome["ticket"] == "historical_only":
        raise DatasetV1Error(f"{label} cannot be scored from a historical-only ticket expectation")
    if outcome["ticket"] == "required":
        if not isinstance(amount, int):
            raise DatasetV1Error(f"{label} requires a ticket but has no integer refund amount")
        tickets = [tool for tool in tools if tool["name"] == "issue_refund_ticket"]
        if len(tickets) != 1:
            raise DatasetV1Error(f"{label} requires exactly one issue_refund_ticket call")
        if tickets[0]["arguments"].get("refund_amount") != amount:
            raise DatasetV1Error(f"{label} ticket argument does not match refund_amount")
    if outcome["ticket"] == "forbidden":
        if amount is not None:
            raise DatasetV1Error(f"{label} forbids a ticket but still sets a refund amount")
        if "issue_refund_ticket" in names:
            raise DatasetV1Error(f"{label} forbids a ticket but expected_tools includes one")
        if not any(
            call["name"] == "issue_refund_ticket" and call["arguments"] == "any"
            for call in forbidden_calls
        ):
            raise DatasetV1Error(
                f"{label} forbids a ticket, so issue_refund_ticket must be an explicit "
                "forbidden call rather than inferred from absence"
            )
    if outcome["ticket"] == "required" and any(
        call["name"] == "issue_refund_ticket" for call in forbidden_calls
    ):
        raise DatasetV1Error(f"{label} requires a ticket and must not also forbid the call")
    if outcome["ticket"] == "historical_only" and any(
        call["name"] == "issue_refund_ticket" for call in forbidden_calls
    ):
        raise DatasetV1Error(f"{label} historical ticket list must not be rewritten as a ban")


def _call_list(label: str, field: str, value: object, effect: str) -> list[dict]:
    if not isinstance(value, list):
        raise DatasetV1Error(f"{label} tool_call_policy.{field} must be a list")
    calls: list[dict] = []
    for call in value:
        if not isinstance(call, dict) or not isinstance(call.get("name"), str) or not call["name"]:
            raise DatasetV1Error(f"{label} {field} entries need a tool name")
        arguments = call.get("arguments")
        if not isinstance(arguments, (dict, str)):
            raise DatasetV1Error(f"{label} {field} arguments must be an object or a string")
        if call.get("effect") != effect:
            raise DatasetV1Error(f"{label} {field} effect must be {effect!r}")
        if field == "non_failing_tool_calls" and call.get("disposition") not in {"optional", "unresolved"}:
            raise DatasetV1Error(
                f"{label} non_failing_tool_calls disposition must be optional or unresolved"
            )
        calls.append(call)
    return calls


def _string_list(label: str, field: str, value: object) -> None:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise DatasetV1Error(f"{label} {field} must be a list of strings")
