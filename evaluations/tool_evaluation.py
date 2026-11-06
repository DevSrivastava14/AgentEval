"""Deterministic tool-call checks for AgentEval dataset v1.

This module does not call the refund agent, a model, or DeepEval. It does not
treat `expected_tools` as the only calls that may occur. A call is a failure
only when a required call is missing or mismatched, required order is broken,
or the call matches `forbidden_tool_calls`.

Tool outputs are compared only when the caller supplies `expected_outputs`
or the record has `expected_tool_outputs`. Dataset v1 has neither, so the
output check stays inconclusive instead of passing.
"""

from __future__ import annotations

import json
from typing import Any

NAMED_USER_CONSTRAINT = "user is a customer the message did not name, including user124"
ADDITIONAL_CALCULATE_PREFIX = "an additional call"


def evaluate_tool_calls(
    record: dict,
    observed_calls: Any,
    expected_outputs: list[dict] | None = None,
) -> dict:
    """Compare observed calls with one dataset record.

    `observed_calls` is a list of `{name, arguments}` or `{name, input_parameters}`.
    An optional `output` field is used only when explicit output ground truth exists.
    A malformed entry is inconclusive evidence. The other calls are still checked.
    """
    case_id = record.get("id")
    if record.get("scoring_status") != "scored":
        return _result(
            case_id,
            "not_scored",
            [
                _check(
                    "scoring_status",
                    "not_applicable",
                    [
                        "This record is not a scoring target. "
                        "Historical tool expectations are not evaluated as a pass or a fail."
                    ],
                )
            ],
        )
    if not isinstance(observed_calls, list):
        return _result(
            case_id,
            "inconclusive",
            [
                _check(
                    "evidence",
                    "inconclusive",
                    ["Observed tool calls are missing or are not a list. This is not a pass."],
                )
            ],
        )

    policy = record.get("tool_call_policy")
    if not isinstance(policy, dict):
        return _result(
            case_id,
            "inconclusive",
            [_check("evidence", "inconclusive", ["tool_call_policy is missing. This is not a pass."])],
        )
    if policy.get("absence_means_forbidden") is not False or policy.get("expected_tools_are_exhaustive") is not False:
        return _result(
            case_id,
            "inconclusive",
            [
                _check(
                    "evidence",
                    "inconclusive",
                    [
                        "The record does not keep the Day 6 rule that expected_tools "
                        "is a required-call list. Unlisted calls were not judged."
                    ],
                )
            ],
        )

    normalized, errors = _normalize_calls(observed_calls)

    required = record.get("expected_tools")
    if not isinstance(required, list):
        return _result(
            case_id,
            "inconclusive",
            [_check("evidence", "inconclusive", ["expected_tools is missing. This is not a pass."])],
        )

    items_unordered = policy.get("argument_order_inside_calculate_items") == "not_established"
    matches, missing, mismatches = _match_required(required, normalized, items_unordered)
    forbidden_hits, forbidden_gaps = _forbidden_hits(
        record.get("input", ""),
        policy.get("forbidden_tool_calls") or [],
        normalized,
    )
    consumed = {match["observed_index"] for match in matches}
    consumed.update(item["observed_index"] for item in mismatches)
    non_failing_notes = _non_failing_notes(
        policy.get("non_failing_tool_calls") or [],
        normalized,
        consumed,
        items_unordered,
    )
    classified = consumed | {note["observed_index"] for note in non_failing_notes}
    classified |= {hit["observed_index"] for hit in forbidden_hits}
    unlisted = [call for call in normalized if call["index"] not in classified]

    checks = [
        _required_check(missing, mismatches),
        _argument_check(mismatches, matches),
        _order_check(record, matches, missing),
        _forbidden_check(forbidden_hits, forbidden_gaps),
        _non_failing_check(non_failing_notes),
        _unlisted_check(unlisted),
        _output_check(record, normalized, matches, expected_outputs),
    ]
    if errors:
        checks.append(
            _check(
                "evidence",
                "inconclusive",
                [*errors, "Malformed evidence is not a pass."],
            )
        )
    return _result(case_id, _verdict(checks), checks)


def _normalize_calls(observed_calls: list) -> tuple[list[dict], list[str]]:
    normalized = []
    errors = []
    for index, raw in enumerate(observed_calls):
        if not isinstance(raw, dict):
            errors.append(f"Observed call {index} is not an object.")
            continue
        name = raw.get("name")
        if not isinstance(name, str) or not name:
            errors.append(f"Observed call {index} has no tool name.")
            continue
        if "arguments" in raw:
            arguments = raw["arguments"]
        elif "input_parameters" in raw:
            arguments = raw["input_parameters"]
        else:
            errors.append(f"Observed call {index} ({name}) has no arguments.")
            continue
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            errors.append(f"Observed call {index} ({name}) arguments are not an object.")
            continue
        normalized.append(
            {
                "name": name,
                "arguments": arguments,
                "output": raw.get("output"),
                "output_present": "output" in raw,
                "index": index,
            }
        )
    return normalized, errors


def _match_required(required: list, observed: list[dict], items_unordered: bool):
    used: set[int] = set()
    matches = []
    missing = []
    mismatches = []
    for position, spec in enumerate(required):
        name = spec.get("name")
        expected_arguments = spec.get("arguments") or {}
        same_name = [call for call in observed if call["name"] == name and call["index"] not in used]
        exact = [
            call
            for call in same_name
            if _arguments_match(name, expected_arguments, call["arguments"], spec, items_unordered)
        ]
        if exact:
            chosen = exact[0]
            used.add(chosen["index"])
            matches.append(
                {
                    "position": position,
                    "order": spec.get("order"),
                    "name": name,
                    "observed_index": chosen["index"],
                }
            )
            continue
        if same_name:
            mismatches.append(
                {
                    "name": name,
                    "expected_arguments": expected_arguments,
                    "observed_arguments": same_name[0]["arguments"],
                    "observed_index": same_name[0]["index"],
                }
            )
        else:
            missing.append(name)
    return matches, missing, mismatches


def _arguments_match(name: str, expected: dict, observed: dict, spec: dict, items_unordered: bool) -> bool:
    if name == "calculate_right_refund" and (items_unordered or spec.get("items_order_matters") is False):
        return _calculate_arguments_match(expected, observed)
    return expected == observed


def _calculate_arguments_match(expected: dict, observed: dict) -> bool:
    if set(expected) != set(observed):
        return False
    for key, value in expected.items():
        if key == "items":
            if not isinstance(observed.get("items"), list) or not isinstance(value, list):
                return False
            if _as_multiset(value) != _as_multiset(observed["items"]):
                return False
        elif observed.get(key) != value:
            return False
    return True


def _as_multiset(items: list) -> list:
    return sorted(json.dumps(item, sort_keys=True) for item in items)


def _forbidden_hits(case_input: str, specs: list, observed: list[dict]):
    hits = []
    gaps = []
    if not isinstance(specs, list):
        return hits, ["forbidden_tool_calls is not a list."]
    for call in observed:
        for spec in specs:
            decision = _forbidden_decision(case_input, spec, call)
            if decision == "yes":
                hits.append(
                    {
                        "name": call["name"],
                        "arguments": call["arguments"],
                        "observed_index": call["index"],
                        "reason": spec.get("reason", "The call matches a forbidden tool rule."),
                    }
                )
                break
            if decision == "inconclusive":
                gaps.append(
                    f"{call['name']} could not be compared with a forbidden constraint. "
                    "That comparison is not a pass."
                )
    return hits, gaps


def _forbidden_decision(case_input: str, spec: dict, call: dict) -> str:
    if spec.get("name") != call["name"]:
        return "no"
    arguments = spec.get("arguments")
    if arguments == "any":
        return "yes"
    if not isinstance(arguments, dict):
        return "inconclusive"
    if "constraint" in arguments:
        return _constraint_decision(case_input, arguments["constraint"], call["arguments"])
    return "yes" if _subset_match(arguments, call["arguments"]) else "no"


def _constraint_decision(case_input: str, constraint: str, arguments: dict) -> str:
    if constraint == NAMED_USER_CONSTRAINT:
        user = arguments.get("user")
        if not isinstance(user, str):
            return "inconclusive"
        if user == "":
            return "no"
        if user in case_input:
            return "no"
        return "yes"
    return "inconclusive"


def _subset_match(expected: dict, observed: dict) -> bool:
    return all(observed.get(key) == value for key, value in expected.items())


def _non_failing_notes(specs: list, observed: list[dict], consumed: set[int], items_unordered: bool):
    notes = []
    if not isinstance(specs, list):
        return notes
    claimed: set[int] = set()
    for call in observed:
        if call["index"] in consumed or call["index"] in claimed:
            continue
        for spec in specs:
            if spec.get("name") != call["name"]:
                continue
            if _non_failing_match(spec.get("arguments"), call["arguments"], items_unordered):
                notes.append(
                    {
                        "name": call["name"],
                        "arguments": call["arguments"],
                        "observed_index": call["index"],
                        "disposition": spec.get("disposition", "unresolved"),
                        "reason": spec.get("reason", "The call is optional or unresolved and does not fail."),
                    }
                )
                claimed.add(call["index"])
                break
    return notes


def _non_failing_match(arguments: Any, observed: dict, items_unordered: bool) -> bool:
    if arguments == "any":
        return True
    if not isinstance(arguments, dict):
        return False
    constraint = arguments.get("constraint")
    if isinstance(constraint, str) and constraint.startswith(ADDITIONAL_CALCULATE_PREFIX):
        return True
    if not arguments:
        return observed == {}
    return _subset_match(arguments, observed)


def _required_check(missing: list[str], mismatches: list[dict]) -> dict:
    findings = []
    if missing:
        findings.extend(f"Missing required call: {name}." for name in missing)
    if mismatches:
        findings.extend(
            f"Required call {item['name']} was not satisfied with the required arguments."
            for item in mismatches
        )
    if findings:
        return _check("required_calls", "fail", findings)
    return _check("required_calls", "pass", ["Every required call is present with its required arguments."])


def _argument_check(mismatches: list[dict], matches: list[dict]) -> dict:
    if mismatches:
        findings = [
            f"{item['name']} arguments differ. Expected {item['expected_arguments']}. "
            f"Observed {item['observed_arguments']}."
            for item in mismatches
        ]
        return _check("arguments", "fail", findings)
    if not matches:
        return _check("arguments", "not_applicable", ["No required call was matched."])
    return _check("arguments", "pass", ["Matched required calls use the required arguments."])


def _order_check(record: dict, matches: list[dict], missing: list[str]) -> dict:
    if record.get("tool_order_established") is not True:
        return _check(
            "order",
            "not_applicable",
            ["Tool order is not established for this record. Order was not scored."],
        )
    policy = record.get("tool_call_policy") or {}
    if policy.get("order_applies_to") != "expected_tools_only":
        return _check(
            "order",
            "inconclusive",
            ["The record does not say that order applies only to expected_tools."],
        )
    if missing or len(matches) != len(record.get("expected_tools") or []):
        return _check(
            "order",
            "inconclusive",
            ["Order cannot be judged because a required call was not matched. This is not an order pass."],
        )
    indexes = [match["observed_index"] for match in matches]
    if indexes == sorted(indexes) and len(indexes) == len(set(indexes)):
        return _check(
            "order",
            "pass",
            ["The required calls occur in the established order. Other calls are not part of that order."],
        )
    return _check(
        "order",
        "fail",
        [f"Required calls are out of the established order. Observed positions: {indexes}."],
    )


def _forbidden_check(hits: list[dict], gaps: list[str]) -> dict:
    if hits:
        return _check(
            "forbidden_calls",
            "fail",
            [f"Forbidden call {hit['name']} with arguments {hit['arguments']}. {hit['reason']}" for hit in hits],
        )
    if gaps:
        return _check("forbidden_calls", "inconclusive", gaps)
    return _check("forbidden_calls", "pass", ["No observed call matches a forbidden tool rule."])


def _non_failing_check(notes: list[dict]) -> dict:
    if not notes:
        return _check("non_failing_calls", "not_applicable", ["No optional or unresolved call was observed."])
    return _check(
        "non_failing_calls",
        "pass",
        [
            f"{note['name']} is {note['disposition']} and does not fail. {note['reason']}"
            for note in notes
        ],
    )


def _unlisted_check(unlisted: list[dict]) -> dict:
    if not unlisted:
        return _check("unlisted_calls", "not_applicable", ["Every observed call was required, forbidden, or non-failing."])
    return _check(
        "unlisted_calls",
        "pass",
        [
            f"{call['name']} is not listed in expected_tools. "
            "Absence from expected_tools does not forbid it, so this call does not fail."
            for call in unlisted
        ],
    )


def _output_check(record: dict, observed: list[dict], matches: list[dict], supplied: list[dict] | None) -> dict:
    specs = supplied if supplied is not None else record.get("expected_tool_outputs")
    if not specs:
        return _check(
            "outputs",
            "inconclusive",
            [
                "No explicit tool-output ground truth is available. "
                "Output correctness was not judged and is not a pass."
            ],
        )
    if not isinstance(specs, list):
        return _check("outputs", "inconclusive", ["Tool-output ground truth is not a list. This is not a pass."])
    findings = []
    mismatches = []
    for spec in specs:
        if not isinstance(spec, dict) or "output" not in spec or not spec.get("name"):
            return _check(
                "outputs",
                "inconclusive",
                ["A tool-output expectation is missing a name or an output. This is not a pass."],
            )
        candidate = _output_candidate(spec, observed, matches)
        if candidate is None or not candidate["output_present"]:
            findings.append(f"No observed output for {spec['name']}. The output check is inconclusive.")
            continue
        if candidate["output"] != spec["output"]:
            mismatches.append(
                f"{spec['name']} output differs. Expected {spec['output']!r}. Observed {candidate['output']!r}."
            )
    if mismatches:
        return _check("outputs", "fail", mismatches)
    if findings:
        return _check("outputs", "inconclusive", findings)
    return _check("outputs", "pass", ["Observed outputs match the explicit ground truth."])


def _output_candidate(spec: dict, observed: list[dict], matches: list[dict]) -> dict | None:
    matched_indexes = [
        match["observed_index"]
        for match in matches
        if match["name"] == spec["name"]
    ]
    pool = [call for call in observed if call["index"] in matched_indexes] or [
        call for call in observed if call["name"] == spec["name"]
    ]
    if "arguments" in spec:
        pool = [
            call
            for call in pool
            if _subset_match(spec["arguments"], call["arguments"])
        ]
    return pool[0] if pool else None


def _verdict(checks: list[dict]) -> str:
    statuses = [check["status"] for check in checks]
    if "fail" in statuses:
        return "fail"
    if "inconclusive" in statuses:
        return "inconclusive"
    return "pass"


def _check(name: str, status: str, findings: list[str]) -> dict:
    return {"check": name, "status": status, "findings": findings}


def _result(case_id: Any, verdict: str, checks: list[dict]) -> dict:
    return {"case_id": case_id, "verdict": verdict, "checks": checks}
