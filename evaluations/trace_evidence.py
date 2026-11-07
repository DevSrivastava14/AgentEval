"""Pair tool calls with ToolMessage results.

The input is a message list already produced by a graph or by a test fixture.
This module does not call a tool, the refund agent, or a model. A missing
result stays missing. An unmatched ToolMessage is kept as unmatched_result.
Its content and status are copied, and the success sentence does not confirm
a refund unless a preceding call has the same tool_call_id.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

TICKET_TOOL = "issue_refund_ticket"
SUCCESS_PREFIX = "a refund ticket has been issued successfully with the amount of "
REJECTION_STATUS = "refund_ticket_rejected"

OUTCOMES = frozenset(
    {
        "missing_result",
        "unmatched_result",
        "malformed_call",
        "handled_error",
        "business_rejection",
        "success",
        "returned",
    }
)

_MISSING = object()


def extract_trace_evidence(messages: Sequence[object]) -> list[dict]:
    """Return tool evidence in message order.

    Each tool call becomes one record. A later ToolMessage is attached when
    its tool_call_id matches a still-open call. A result without that id is
    appended as unmatched_result, including when its content is the exact
    ticket success sentence. That outcome does not confirm a refund. Status
    and content are copied from the ToolMessage; they are left as None when
    no ToolMessage was paired. Confirmed success requires a paired call.
    """
    if isinstance(messages, (str, bytes)) or not isinstance(messages, Sequence):
        raise TypeError("messages must be a sequence of message objects")

    records: list[dict] = []
    open_calls: dict[str, list[int]] = defaultdict(list)

    for message in messages:
        for call in _tool_calls(message):
            record = _call_record(len(records), call)
            records.append(record)
            call_id = record["tool_call_id"]
            if record["outcome"] == "missing_result" and isinstance(call_id, str):
                open_calls[call_id].append(len(records) - 1)

        if _message_kind(message) != "tool":
            continue
        result = _result_fields(message)
        call_id = result["tool_call_id"]
        if isinstance(call_id, str) and open_calls.get(call_id):
            index = open_calls[call_id].pop(0)
            _attach_result(records[index], result)
            continue
        records.append(_unmatched_record(len(records), result))

    return records


def _call_record(order: int, call: object) -> dict:
    if not isinstance(call, Mapping):
        return _blank(order, outcome="malformed_call", name=None, tool_call_id=None)
    name = call.get("name")
    call_id = call.get("id", call.get("tool_call_id", _MISSING))
    raw_arguments = call.get("args", call.get("arguments", _MISSING))
    return {
        "order": order,
        "name": name if isinstance(name, str) else None,
        "arguments": _copy_arguments(raw_arguments),
        "tool_call_id": call_id if isinstance(call_id, str) else None,
        "content": None,
        "status": None,
        "outcome": "missing_result",
        "result_name": None,
        "result_observed": False,
        "matched": False,
    }


def _attach_result(record: dict, result: dict) -> None:
    record["content"] = result["content"]
    record["status"] = result["status"]
    record["result_name"] = result["name"]
    record["result_observed"] = True
    record["matched"] = True
    record["outcome"] = _classify(
        record["name"] if isinstance(record["name"], str) else result["name"],
        result["name"],
        result["content"],
        result["status"],
    )


def _unmatched_record(order: int, result: dict) -> dict:
    record = _blank(
        order,
        outcome="unmatched_result",
        name=result["name"],
        tool_call_id=result["tool_call_id"],
    )
    record["content"] = result["content"]
    record["status"] = result["status"]
    record["result_name"] = result["name"]
    record["result_observed"] = True
    record["outcome"] = "unmatched_result"
    return record


def _blank(order: int, *, outcome: str, name: str | None, tool_call_id: str | None) -> dict:
    return {
        "order": order,
        "name": name,
        "arguments": None,
        "tool_call_id": tool_call_id,
        "content": None,
        "status": None,
        "outcome": outcome,
        "result_name": None,
        "result_observed": False,
        "matched": False,
    }


def _classify(call_name: object, result_name: object, content: object, status: object) -> str:
    if status == "error":
        return "handled_error"
    if _is_rejection(content):
        return "business_rejection"
    ticket_name = result_name if isinstance(result_name, str) else call_name
    if ticket_name == TICKET_TOOL and _is_ticket_success(content):
        return "success"
    return "returned"


def _is_rejection(content: object) -> bool:
    if isinstance(content, Mapping):
        return content.get("status") == REJECTION_STATUS
    if not isinstance(content, str):
        return False
    try:
        payload = json.loads(content)
    except json.JSONDecodeError:
        return False
    return isinstance(payload, dict) and payload.get("status") == REJECTION_STATUS


def _is_ticket_success(content: object) -> bool:
    if not isinstance(content, str) or not content.startswith(SUCCESS_PREFIX):
        return False
    amount_text = content[len(SUCCESS_PREFIX):]
    return bool(amount_text) and amount_text.isdigit() and str(int(amount_text)) == amount_text


def _copy_arguments(value: object) -> dict | None:
    if value is _MISSING or not isinstance(value, Mapping):
        return None
    return dict(value)


def _result_fields(message: object) -> dict:
    return {
        "name": _field(message, "name"),
        "tool_call_id": _field(message, "tool_call_id"),
        "content": _content(message),
        "status": _status(message),
    }


def _content(message: object) -> Any:
    if isinstance(message, Mapping):
        return message.get("content")
    return getattr(message, "content", None)


def _status(message: object) -> str | None:
    if isinstance(message, Mapping):
        value = message.get("status", _MISSING)
    else:
        value = getattr(message, "status", _MISSING)
    if value is _MISSING or not isinstance(value, str):
        return None
    return value


def _field(message: object, key: str) -> str | None:
    if isinstance(message, Mapping):
        value = message.get(key)
    else:
        value = getattr(message, key, None)
    return value if isinstance(value, str) else None


def _tool_calls(message: object) -> list:
    if isinstance(message, Mapping):
        calls = message.get("tool_calls")
    else:
        calls = getattr(message, "tool_calls", None)
    if not isinstance(calls, list):
        return []
    return calls


def _message_kind(message: object) -> str | None:
    if isinstance(message, Mapping):
        value = message.get("type") or message.get("role")
    else:
        value = getattr(message, "type", None)
        if not isinstance(value, str):
            value = getattr(message, "role", None)
    if value == "assistant":
        return "ai"
    return value if isinstance(value, str) else None
