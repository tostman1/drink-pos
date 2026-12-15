"""RL-15 DP-044 non-destructive reminder-retention assessment.

Pure, stdlib-only, read-only policy assessment for the approved retention
rule: reminder-history records associated with a debt may be reviewed for
retention 12 calendar months **after the associated debt is fully settled**.
This module approves the assessment only, never its execution:

* No record deletion or modification of any kind. No financial, provider,
  reconciliation, legal, or audit record is read, written, or touched. No
  network, database, scheduler, or member-contact involvement. A positive
  review assessment does not authorize destruction: legal validation must be
  explicit before any review eligibility, and even that only grants a review.
* Fail closed. Missing or unknown settlement state, holds, or legal
  validation never yield review eligibility, and no deadline is ever inferred
  from unsettled or unknown debt. Deadlines are computed solely from an
  authoritative, aware, non-future settlement timestamp — never from the last
  reminder, the current balance, or payment callbacks.
* Aware datetimes are normalized to UTC. The deadline adds exactly 12
  calendar months to the settlement timestamp at the exact same time of day,
  clamped to the end of the target month (29 February clamps to 28 February);
  the boundary is inclusive.
* Malformed arguments raise ``ValueError`` with generic messages only.

Integration boundary: callers must pass authoritative full-settlement
evidence (``debt_fully_settled`` plus ``fully_settled_at``) from the
settlement/reconciliation layer; this module accepts no other debt state.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import datetime, timezone

__all__ = [
    "RETENTION_MONTHS",
    "STATUS_FUTURE_SETTLEMENT_TIMESTAMP",
    "STATUS_HELD",
    "STATUS_LEGAL_VALIDATION_REQUIRED",
    "STATUS_MISSING_SETTLEMENT_TIMESTAMP",
    "STATUS_REVIEW_ELIGIBLE",
    "STATUS_UNSETTLED",
    "STATUS_UNKNOWN_HOLD",
    "STATUS_WAITING",
    "RetentionAssessment",
    "assess_retention",
]

RETENTION_MONTHS = 12

STATUS_UNSETTLED = "UNSETTLED"
STATUS_MISSING_SETTLEMENT_TIMESTAMP = "MISSING_SETTLEMENT_TIMESTAMP"
STATUS_FUTURE_SETTLEMENT_TIMESTAMP = "FUTURE_SETTLEMENT_TIMESTAMP"
STATUS_HELD = "HELD"
STATUS_UNKNOWN_HOLD = "UNKNOWN_HOLD"
STATUS_LEGAL_VALIDATION_REQUIRED = "LEGAL_VALIDATION_REQUIRED"
STATUS_WAITING = "WAITING"
STATUS_REVIEW_ELIGIBLE = "REVIEW_ELIGIBLE"


@dataclass(frozen=True)
class RetentionAssessment:
    """Immutable, read-only assessment; review eligibility is not a destruction authorization."""

    status: str
    review_after: datetime | None
    eligible_for_review: bool


def _aware_utc(value: object, name: str) -> datetime:
    if type(value) is not datetime:
        raise ValueError(f"{name} must be an aware datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be an aware datetime")
    try:
        return value.astimezone(timezone.utc)
    except (OverflowError, ValueError):
        raise ValueError("Unsupported retention datetime range") from None


def _strict_bool(value: object, name: str) -> bool | None:
    if value is None or type(value) is bool:
        return value
    raise ValueError(f"{name} must be a boolean or None for unknown")


def _add_calendar_months(value: datetime, months: int) -> datetime:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    try:
        return value.replace(year=year, month=month, day=day)
    except (OverflowError, ValueError):
        raise ValueError("Unsupported retention datetime range") from None


def assess_retention(
    *,
    now: object,
    fully_settled_at: object,
    debt_fully_settled: object,
    financial_hold: object,
    provider_hold: object,
    reconciliation_hold: object,
    legal_hold: object,
    legal_validated: object,
) -> RetentionAssessment:
    """Fail-closed read-only retention assessment; never deletes or mutates anything.

    All arguments are keyword-only. ``now`` must be an aware datetime; both
    datetimes are normalized to UTC. Boolean arguments accept only ``bool`` or
    ``None`` (unknown). Priority: debt settlement state, settlement evidence,
    then holds (any ``True`` -> ``HELD``, any unknown -> ``UNKNOWN_HOLD``),
    then explicit legal validation, then the 12-calendar-month deadline.
    """
    now_utc = _aware_utc(now, "now")
    settled_debt = _strict_bool(debt_fully_settled, "debt_fully_settled")
    holds = (
        _strict_bool(financial_hold, "financial_hold"),
        _strict_bool(provider_hold, "provider_hold"),
        _strict_bool(reconciliation_hold, "reconciliation_hold"),
        _strict_bool(legal_hold, "legal_hold"),
    )
    legal_validated = _strict_bool(legal_validated, "legal_validated")
    settled_at_utc = _aware_utc(fully_settled_at, "fully_settled_at") if fully_settled_at is not None else None

    # Unknown or unsettled debt: no deadline inference, no eligibility.
    if settled_debt is not True:
        return RetentionAssessment(STATUS_UNSETTLED, None, False)
    if settled_at_utc is None:
        return RetentionAssessment(STATUS_MISSING_SETTLEMENT_TIMESTAMP, None, False)
    if settled_at_utc > now_utc:
        return RetentionAssessment(STATUS_FUTURE_SETTLEMENT_TIMESTAMP, None, False)

    deadline = _add_calendar_months(settled_at_utc, RETENTION_MONTHS)

    # Any hold — explicit or unknown — conservatively retains the records.
    if any(hold is True for hold in holds):
        return RetentionAssessment(STATUS_HELD, deadline, False)
    if any(hold is None for hold in holds):
        return RetentionAssessment(STATUS_UNKNOWN_HOLD, deadline, False)

    # Legal validation must be explicitly True; it is a precondition for
    # review eligibility, not an authorization to destroy records.
    if legal_validated is not True:
        return RetentionAssessment(STATUS_LEGAL_VALIDATION_REQUIRED, deadline, False)
    if now_utc < deadline:
        return RetentionAssessment(STATUS_WAITING, deadline, False)
    return RetentionAssessment(STATUS_REVIEW_ELIGIBLE, deadline, True)
