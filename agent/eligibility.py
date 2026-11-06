"""Deterministic refund eligibility for a user and a list of purchase names.

The caller supplies the reference date. This module does not read the process
clock, call a model, issue a ticket, or change `calculate_right_refund`.
The refund window is inclusive: 0–30 calendar days are eligible, and more
than 30 days are ineligible. Exactly 30 days is eligible because a refund is
unavailable only after 30 days.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from data import users_data

ELIGIBLE = "eligible"
INELIGIBLE = "ineligible"
NOT_EVALUATED = "not_evaluated"

REASON_FEWER_THAN_30 = "fewer_than_30_days"
REASON_OLDER_THAN_30 = "older_than_30_days"
REASON_EXACTLY_30 = "exactly_30_days"
REASON_FUTURE = "future_dated"
REASON_NOT_OWNED = "not_owned"
REASON_UNKNOWN_USER = "unknown_user"
REASON_UNPARSEABLE_DATE = "unparseable_date"
REASON_INCOMPLETE = "incomplete_record"
REASON_INVALID_NAME = "invalid_name"

AGE_LIMIT_DAYS = 30


def parse_catalog_date(value: object) -> date | None:
    """Parse a catalog date, including unpadded forms such as `2026-10-5`."""
    if not isinstance(value, str):
        return None
    parts = value.split("-")
    if len(parts) != 3 or any(part == "" or not part.isdigit() for part in parts):
        return None
    year, month, day = (int(part) for part in parts)
    try:
        return date(year, month, day)
    except ValueError:
        return None


def is_calendar_date(value: object) -> bool:
    """Return True only for a calendar `datetime.date`.

    `datetime.datetime` is a subclass of `date` and is not a calendar date.
    """
    return type(value) is date


def evaluate_refund_eligibility(
    user: str,
    item_names: list[str],
    *,
    reference_date: date,
    catalog: dict | None = None,
) -> dict:
    """Classify each requested purchase against one injected reference date.

    Unknown users are not classified as eligible or ineligible. A name that is
    not in that user's catalog is ineligible because it is not owned. Age is
    the number of calendar days from the purchase date through `reference_date`.
    Ages of 0 through 30 days are eligible. `reference_date` must be a calendar
    date. A `datetime` is rejected.
    """
    if not is_calendar_date(reference_date):
        raise TypeError("reference_date must be a datetime.date")
    source = users_data if catalog is None else catalog
    names = item_names if isinstance(item_names, list) else []
    if not isinstance(user, str) or not isinstance(source, dict) or user not in source:
        return _result(
            user,
            False,
            reference_date,
            [_not_evaluated(name, REASON_UNKNOWN_USER) for name in names],
        )
    record = source[user]
    if not isinstance(record, dict):
        return _result(
            user,
            False,
            reference_date,
            [_not_evaluated(name, REASON_UNKNOWN_USER) for name in names],
        )
    return _result(
        user,
        True,
        reference_date,
        [_classify_purchase(record, name, reference_date) for name in names],
    )


def _classify_purchase(record: dict, name: object, reference_date: date) -> dict:
    if not isinstance(name, str) or name == "":
        return _not_evaluated(name, REASON_INVALID_NAME)
    purchase = record.get(name)
    if not isinstance(purchase, dict):
        return _purchase_row(name, INELIGIBLE, REASON_NOT_OWNED, None, None, None)
    purchase_date = parse_catalog_date(purchase.get("date"))
    price = purchase.get("price")
    if purchase_date is None:
        return _purchase_row(name, NOT_EVALUATED, REASON_UNPARSEABLE_DATE, None, None, _price(price))
    if not isinstance(price, int) or isinstance(price, bool):
        return _purchase_row(
            name,
            NOT_EVALUATED,
            REASON_INCOMPLETE,
            purchase.get("date") if isinstance(purchase.get("date"), str) else None,
            None,
            None,
        )
    age_days = (reference_date - purchase_date).days
    stored_date = purchase.get("date")
    if age_days < 0:
        return _purchase_row(name, INELIGIBLE, REASON_FUTURE, stored_date, age_days, price)
    if age_days > AGE_LIMIT_DAYS:
        return _purchase_row(name, INELIGIBLE, REASON_OLDER_THAN_30, stored_date, age_days, price)
    if age_days == AGE_LIMIT_DAYS:
        return _purchase_row(name, ELIGIBLE, REASON_EXACTLY_30, stored_date, age_days, price)
    return _purchase_row(name, ELIGIBLE, REASON_FEWER_THAN_30, stored_date, age_days, price)


def _price(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _not_evaluated(name: object, reason: str) -> dict:
    return _purchase_row(name, NOT_EVALUATED, reason, None, None, None)


def _purchase_row(
    name: object,
    status: str,
    reason: str,
    purchase_date: str | None,
    age_days: int | None,
    price: int | None,
) -> dict:
    return {
        "name": name,
        "status": status,
        "reason": reason,
        "purchase_date": purchase_date,
        "age_days": age_days,
        "price": price,
    }


def _result(user: object, user_found: bool, reference_date: date, purchases: list[dict]) -> dict[str, Any]:
    return {
        "user": user,
        "user_found": user_found,
        "reference_date": reference_date.isoformat(),
        "purchases": purchases,
    }
