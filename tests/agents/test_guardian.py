"""
Unit tests for the Guardian Agent — kill switch and price hike logic.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from agents.guardian.kill_switch import calculate_kill_switch_status
from shared.models import KillSwitchStatus


def test_kill_switch_green():
    future = datetime.now(timezone.utc) + timedelta(days=10)
    status, days = calculate_kill_switch_status(future)
    assert status == KillSwitchStatus.GREEN
    assert days > 7


def test_kill_switch_yellow():
    future = datetime.now(timezone.utc) + timedelta(days=5)
    status, days = calculate_kill_switch_status(future)
    assert status == KillSwitchStatus.YELLOW
    assert 3 <= days <= 7


def test_kill_switch_red():
    future = datetime.now(timezone.utc) + timedelta(days=1)
    status, days = calculate_kill_switch_status(future)
    assert status == KillSwitchStatus.RED
    assert days < 3


def test_kill_switch_none_billing_date():
    status, days = calculate_kill_switch_status(None)
    assert status == KillSwitchStatus.GREEN
    assert days == -1
