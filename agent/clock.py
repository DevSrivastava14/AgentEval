"""Agent clock used by the refund tools.

The default is `date.today()`. An evaluation run may set one calendar date
for that run. The override is process-local, so tool threads see the same
date, and it does not change the system clock. Production calls leave it unset.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date

_override: date | None = None


def current_agent_date() -> date:
    """Return the evaluation date, or today's date when no run has set one."""
    if _override is None:
        return date.today()
    return _override


@contextmanager
def use_agent_clock(day: date):
    """Use `day` for `get_today_date` and ticket eligibility until this block ends."""
    global _override
    if type(day) is not date:
        raise TypeError("agent clock must be a datetime.date")
    if _override is not None:
        raise RuntimeError("an agent clock is already set")
    _override = day
    try:
        yield day
    finally:
        _override = None
