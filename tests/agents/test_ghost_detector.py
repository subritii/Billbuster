"""
Unit tests for the Ghost Plan Detector agent.
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

import pytest

from agents.ghost_detector.agent import GhostPlanDetector


@pytest.fixture
def mock_db():
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    return db


@pytest.fixture
def mock_bus():
    bus = AsyncMock()
    bus.publish = AsyncMock()
    return bus


@pytest.mark.asyncio
async def test_batch_decode_merchants_returns_dict(mock_db, mock_bus):
    """GhostPlanDetector._batch_decode_merchants should return a dict keyed by merchant_raw."""
    agent = GhostPlanDetector(db=mock_db, bus=mock_bus)

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text='[{"merchant_raw": "NFLX", "merchant_name": "Netflix", "category": "streaming", "cancel_url": "https://netflix.com/cancel", "confidence": 0.99, "reasoning": "Well-known streaming service"}]')]

    with patch.object(agent._client.messages, "create", new=AsyncMock(return_value=mock_response)):
        result = await agent._batch_decode_merchants(["NFLX"])

    assert "NFLX" in result
    assert result["NFLX"]["merchant_name"] == "Netflix"
    assert result["NFLX"]["category"] == "streaming"


@pytest.mark.asyncio
async def test_detect_subscription_returns_dict(mock_db, mock_bus):
    """GhostPlanDetector._detect_subscription should return a parsed dict."""
    agent = GhostPlanDetector(db=mock_db, bus=mock_bus)

    mock_txn = MagicMock()
    mock_txn.date = MagicMock()
    mock_txn.date.date = MagicMock(return_value="2026-01-01")
    mock_txn.amount = "14.99"

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text='{"is_subscription": true, "billing_cycle_days": 30, "is_trial": false, "trial_end_estimate": null, "confidence": 0.95}')]

    with patch.object(agent._client.messages, "create", new=AsyncMock(return_value=mock_response)):
        result = await agent._detect_subscription("Netflix", [mock_txn])

    assert result["is_subscription"] is True
    assert result["billing_cycle_days"] == 30
