"""
Kill Switch Window Calculator.

Determines how safe it is to cancel a subscription right now:
  GREEN  — > 7 days until next billing (safe to cancel)
  YELLOW — 3–7 days (act soon)
  RED    — < 3 days (you may still be charged)
"""
from __future__ import annotations

from datetime import datetime, timezone

from shared.models import KillSwitchStatus

GREEN_THRESHOLD_DAYS = 7
YELLOW_THRESHOLD_DAYS = 3


def calculate_kill_switch_status(
    next_billing_date: datetime | None,
) -> tuple[KillSwitchStatus, int]:
    """
    Returns (status, days_until_billing).
    If next_billing_date is unknown, defaults to GREEN with -1 days.
    """
    if next_billing_date is None:
        return KillSwitchStatus.GREEN, -1

    now = datetime.now(timezone.utc)
    if next_billing_date.tzinfo is None:
        next_billing_date = next_billing_date.replace(tzinfo=timezone.utc)

    days_remaining = (next_billing_date - now).days

    if days_remaining > GREEN_THRESHOLD_DAYS:
        return KillSwitchStatus.GREEN, days_remaining
    elif days_remaining >= YELLOW_THRESHOLD_DAYS:
        return KillSwitchStatus.YELLOW, days_remaining
    else:
        return KillSwitchStatus.RED, days_remaining
