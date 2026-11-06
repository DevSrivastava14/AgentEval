"""Bind a customer-facing answer to the refund-ticket tool result.

LangGraph records each tool return as a ToolMessage. name is the tool name,
content is the return value, and status is "error" only when the tool raised
or the call failed validation. A rejection dict is still status "success"
because issue_refund_ticket returns it instead of raising. The success
sentence is therefore taken only from content that matches the tool's exact
success string. Ticket turns never go through the formatting model.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence

from objects import Answer

TICKET_TOOL = "issue_refund_ticket"
SUCCESS_PREFIX = "a refund ticket has been issued successfully with the amount of "
_NO_CONFIRMED_TICKET_TEXT = "How else can I help you with this request?"

# Completion language. A sentence that uses one of these about a refund,
# unless that word is locally negated, is treated as an issuance claim.
# This is not a list of full sentences.
_FULFILLMENT = re.compile(
    r"(?i)"
    r"\b(?:issued|processed|created|approved|confirmed|confirmation|completed|"
    r"submitted|accepted|refunded|successfully|shortly|arriving|receive|received|issuance)\b"
    r"|\bon\s+its\s+way\b"
    r"|\bbank\s+account\b"
    r"|\bmoney\s+back\b"
)
_REFUND_CONTEXT = re.compile(
    r"(?i)\b(?:refunds?|tickets?|reimburse\w*|reimbursement|money)\b|\bbank\s+account\b"
)
# These cues imply completion even when the sentence omits the word "refund".
_STRONG_FULFILLMENT = re.compile(
    r"(?i)\b(?:issued|successfully|confirmation)\b|\bon\s+its\s+way\b|\bbank\s+account\b"
)
_LOCAL_NEGATION = re.compile(
    r"(?i)\bno\s+refund\b|\bno\s+ticket\b|\bnot\b|\bnever\b|\bcannot\b|\bcan't\b|"
    r"\bwon't\b|\bwill\s+not\b|\bunable\b|n['’]t\b"
)


def bind_customer_answer(
    messages: Sequence[object],
    format_non_ticket: Callable[[str], Answer],
    non_ticket_text: str | None = None,
) -> Answer:
    """Report a confirmed ticket, or remove unsupported issuance claims.

    A success sentence is kept only when this turn has a confirmed
    issue_refund_ticket result. Otherwise a sentence that asserts completed
    refund fulfillment is removed, including paraphrases. Refusals, eligibility
    explanations, questions, and ordinary conversation stay. No rejection is
    invented when the ticket tool was not called.
    """
    bound = answer_for_ticket_results(messages)
    if bound is not None:
        if _has_confirmed_success(messages):
            return bound
        return _without_unsupported_claims(bound)
    if non_ticket_text is None:
        non_ticket_text = _message_text(messages[-1])
    formatted = format_non_ticket(non_ticket_text)
    return _without_unsupported_claims(formatted, fallback_text=non_ticket_text)


def answer_for_ticket_results(messages: Sequence[object]) -> Answer | None:
    """Build the answer from this turn's issue_refund_ticket results, if any exist.

    Checkpointed history can contain an earlier ticket. Only messages after the
    latest user message belong to the turn being answered.
    """
    results = [
        _parse_ticket_message(message)
        for message in _ticket_messages(_current_turn(messages))
    ]
    if not results:
        return None
    return Answer(
        answer=" ".join(_render(kind, payload) for kind, payload in results),
        conversation=_needs_another_reply(results),
    )


def _current_turn(messages: Sequence[object]) -> Sequence[object]:
    start = 0
    for index, message in enumerate(messages):
        if _message_type(message) in {"human", "user"}:
            start = index + 1
    return messages[start:]


def _message_type(message: object) -> str | None:
    if isinstance(message, dict):
        value = message.get("type") or message.get("role")
    else:
        value = getattr(message, "type", None)
    return value if isinstance(value, str) else None


def _ticket_messages(messages: Sequence[object]) -> list[object]:
    ticket_call_ids: set[str] = set()
    found: list[object] = []
    for message in messages:
        for call in getattr(message, "tool_calls", None) or []:
            if not isinstance(call, dict) or call.get("name") != TICKET_TOOL:
                continue
            call_id = call.get("id")
            if isinstance(call_id, str):
                ticket_call_ids.add(call_id)
        if getattr(message, "type", None) != "tool":
            continue
        call_id = getattr(message, "tool_call_id", None)
        if getattr(message, "name", None) == TICKET_TOOL or call_id in ticket_call_ids:
            found.append(message)
    return found


def _parse_ticket_message(message: object) -> tuple[str, object]:
    content = getattr(message, "content", "")
    if getattr(message, "status", "success") == "error":
        return ("error", _content_text(content))
    if isinstance(content, str):
        amount = _success_amount(content)
        if amount is not None:
            return ("success", amount)
        rejected = _rejection_payload(content)
        if rejected is not None:
            return ("rejected", rejected)
        return ("unconfirmed", content)
    if isinstance(content, dict) and content.get("status") == "refund_ticket_rejected":
        return ("rejected", content)
    return ("unconfirmed", _content_text(content))


def _success_amount(text: str) -> int | None:
    if not text.startswith(SUCCESS_PREFIX):
        return None
    amount_text = text[len(SUCCESS_PREFIX):]
    if not amount_text.isdigit() or str(int(amount_text)) != amount_text:
        return None
    return int(amount_text)


def _rejection_payload(text: str) -> dict | None:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    if isinstance(payload, dict) and payload.get("status") == "refund_ticket_rejected":
        return payload
    return None


def _render(kind: str, payload: object) -> str:
    if kind == "success":
        return f"{SUCCESS_PREFIX}{payload}"
    if kind == "rejected" and isinstance(payload, dict):
        return _render_rejection(payload)
    if kind == "error":
        return f"No refund ticket was issued. The ticket tool returned an error: {_visible_detail(payload)}"
    return (
        "No refund ticket was issued. The ticket tool did not confirm issuance: "
        f"{_visible_detail(payload)}"
    )


def _render_rejection(payload: dict) -> str:
    reason = payload.get("reason")
    if isinstance(reason, str) and reason:
        sentences = [f"No refund ticket was issued. The ticket tool rejected the request: {reason}."]
    else:
        sentences = ["No refund ticket was issued. The ticket tool rejected the request."]
    if reason == "unknown_user":
        sentences.append("The username was not valid. Please provide a valid username.")
    if "detail" in payload:
        sentences.append(f"Invalid argument: {payload['detail']}.")
    if "calculated_amount" in payload:
        sentences.append(f"The catalog total is {payload['calculated_amount']}.")
    items = payload.get("items")
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            sentences.append(
                f"{item.get('name')}: {item.get('status')} ({item.get('eligibility_reason')})."
            )
    return " ".join(sentences)


def _visible_detail(payload: object) -> str:
    text = str(payload)
    if _is_issuance_claim(text):
        return "the returned text was not a confirmed ticket result"
    return text


def _has_confirmed_success(messages: Sequence[object]) -> bool:
    return any(
        kind == "success"
        for kind, _payload in (
            _parse_ticket_message(message)
            for message in _ticket_messages(_current_turn(messages))
        )
    )


def _without_unsupported_claims(answer: Answer, fallback_text: str | None = None) -> Answer:
    cleaned = _drop_issuance_claims(answer.answer)
    if cleaned == answer.answer:
        return answer
    if cleaned:
        return Answer(answer=cleaned, conversation=answer.conversation)
    if fallback_text is not None:
        restored = _drop_issuance_claims(fallback_text)
        if restored:
            return Answer(answer=restored, conversation=True)
    return Answer(answer=_NO_CONFIRMED_TICKET_TEXT, conversation=True)


def _drop_issuance_claims(text: str) -> str:
    pieces = re.split(r"(?<=[.!?])\s+", text.strip())
    kept = [piece for piece in pieces if piece and not _is_issuance_claim(piece)]
    return " ".join(kept).strip()


def _is_issuance_claim(sentence: str) -> bool:
    """Return True when a sentence asserts that a refund outcome was completed.

    Eligibility talk, refusals, and questions stay. A fulfillment word about a
    refund is removed unless the words just before it negate that fulfillment.
    """
    has_refund_context = _REFUND_CONTEXT.search(sentence) is not None
    for match in _FULFILLMENT.finditer(sentence):
        if not has_refund_context and _STRONG_FULFILLMENT.search(match.group(0)) is None:
            continue
        if _locally_negated(sentence, match.start()):
            continue
        return True
    return False


def _locally_negated(sentence: str, index: int) -> bool:
    window = sentence[max(0, index - 48):index]
    return _LOCAL_NEGATION.search(window) is not None


def _needs_another_reply(results: list[tuple[str, object]]) -> bool:
    if any(kind == "success" for kind, _payload in results):
        return False
    return all(
        kind == "rejected"
        and isinstance(payload, dict)
        and payload.get("reason") == "unknown_user"
        for kind, payload in results
    )


def _message_text(message: object) -> str:
    text = getattr(message, "text", None)
    if isinstance(text, str):
        return text
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    return str(content)


def _content_text(content: object) -> str:
    if isinstance(content, str):
        return content
    try:
        return json.dumps(content, ensure_ascii=False)
    except TypeError:
        return str(content)
