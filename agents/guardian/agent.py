"""
Guardian Agent
==============
Monitors subscriptions for price hikes, upcoming trial expirations,
and kill switch status. Runs daily (cron) + on SUBSCRIPTION_CLASSIFIED.

Emits:
  - PRICE_HIKE_DETECTED
  - TRIAL_EXPIRING
  - KILL_SWITCH_STATUS_UPDATE
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.guardian.kill_switch import calculate_kill_switch_status
from agents.guardian.price_monitor import detect_price_hikes
from db.schema import SubscriptionModel, TransactionModel
from shared.events import (
    KillSwitchStatusUpdateEvent,
    PriceHikeDetectedEvent,
    TrialExpiringEvent,
)

logger = logging.getLogger(__name__)

TRIAL_ALERT_HOURS = 24  # Alert when trial expires within this many hours


class GuardianAgent:
    """
    Scans all subscriptions for a user and fires alert events as needed.
    """

    def __init__(self, db: AsyncSession, bus) -> None:
        self._db = db
        self._bus = bus

    async def run(self, user_id: str, subscription_id: str | None = None) -> None:
        """
        If subscription_id is given, scan that subscription only.
        Otherwise scan all subscriptions for the user (daily cron mode).
        """
        logger.info("GuardianAgent running for user %s", user_id)

        if subscription_id:
            result = await self._db.execute(
                select(SubscriptionModel).where(
                    SubscriptionModel.id == subscription_id,
                    SubscriptionModel.user_id == user_id,
                )
            )
            subscriptions = [result.scalar_one_or_none()]
            subscriptions = [s for s in subscriptions if s is not None]
        else:
            result = await self._db.execute(
                select(SubscriptionModel).where(
                    SubscriptionModel.user_id == user_id
                )
            )
            subscriptions = result.scalars().all()

        for sub in subscriptions:
            await self._check_price_hike(user_id, sub)
            await self._check_trial_expiry(user_id, sub)
            await self._update_kill_switch(user_id, sub)

        await self._db.commit()

    async def _check_price_hike(
        self, user_id: str, sub: SubscriptionModel
    ) -> None:
        """Find the most recent transaction for this subscription and check for a price hike."""
        result = await self._db.execute(
            select(TransactionModel)
            .where(
                TransactionModel.user_id == user_id,
                TransactionModel.merchant_raw == sub.merchant_raw,
            )
            .order_by(TransactionModel.date.desc())
            .limit(1)
        )
        latest_txn = result.scalar_one_or_none()
        if latest_txn is None:
            return

        hike = await detect_price_hikes(
            db=self._db,
            user_id=user_id,
            subscription_id=sub.id,
            new_transaction=latest_txn,
        )
        if hike is None:
            return

        event = PriceHikeDetectedEvent(
            user_id=user_id,
            payload={
                "price_hike_id": hike.id,
                "subscription_id": sub.id,
                "transaction_id": hike.transaction_id,
                "merchant_name": sub.merchant_name,
                "previous_amount": str(hike.previous_amount),
                "new_amount": str(hike.new_amount),
                "delta": str(hike.delta),
                "annual_impact": str(hike.annual_impact),
            },
        )
        await self._bus.publish(event)

    async def _check_trial_expiry(
        self, user_id: str, sub: SubscriptionModel
    ) -> None:
        """Emit TRIAL_EXPIRING if the trial ends within TRIAL_ALERT_HOURS."""
        if not sub.is_trial or sub.trial_end_date is None:
            return

        trial_end = sub.trial_end_date
        if trial_end.tzinfo is None:
            trial_end = trial_end.replace(tzinfo=timezone.utc)

        now = datetime.now(timezone.utc)
        hours_remaining = (trial_end - now).total_seconds() / 3600

        if 0 < hours_remaining <= TRIAL_ALERT_HOURS:
            event = TrialExpiringEvent(
                user_id=user_id,
                payload={
                    "subscription_id": sub.id,
                    "merchant_name": sub.merchant_name,
                    "trial_end_date": trial_end.isoformat(),
                    "hours_remaining": round(hours_remaining, 1),
                },
            )
            await self._bus.publish(event)
            logger.info("Trial expiry alert for %s (%.1fh remaining)", sub.merchant_name, hours_remaining)

    async def _update_kill_switch(
        self, user_id: str, sub: SubscriptionModel
    ) -> None:
        """Recalculate kill switch status and emit event if it changed."""
        new_status, days_remaining = calculate_kill_switch_status(sub.next_billing_date)

        if sub.kill_switch_status == new_status.value:
            return  # No change

        previous_status = sub.kill_switch_status
        sub.kill_switch_status = new_status.value

        event = KillSwitchStatusUpdateEvent(
            user_id=user_id,
            payload={
                "subscription_id": sub.id,
                "merchant_name": sub.merchant_name,
                "status": new_status.value,
                "previous_status": previous_status,
                "days_until_billing": days_remaining,
            },
        )
        await self._bus.publish(event)
        logger.info(
            "Kill switch status for %s: %s → %s (%d days)",
            sub.merchant_name, previous_status, new_status.value, days_remaining,
        )
