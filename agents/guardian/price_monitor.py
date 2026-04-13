"""
Price Hike Monitor — detects billing increases ≥ $0.01.
"""
from __future__ import annotations

import logging
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import PriceHikeModel, SubscriptionModel, TransactionModel
from shared.models import PriceHike

logger = logging.getLogger(__name__)

MIN_HIKE_DELTA = Decimal("0.01")


async def detect_price_hikes(
    db: AsyncSession,
    user_id: str,
    subscription_id: str,
    new_transaction: TransactionModel,
) -> PriceHike | None:
    """
    Compare the new transaction amount against the subscription baseline.
    If the charge increased by ≥ $0.01, record a PriceHike and update the baseline.
    Returns the PriceHike if one was detected, otherwise None.
    """
    result = await db.execute(
        select(SubscriptionModel).where(
            SubscriptionModel.id == subscription_id,
            SubscriptionModel.user_id == user_id,
        )
    )
    subscription = result.scalar_one_or_none()
    if subscription is None:
        logger.warning("Subscription %s not found", subscription_id)
        return None

    delta = new_transaction.amount - subscription.amount_baseline
    if delta < MIN_HIKE_DELTA:
        return None  # No hike (or a decrease — not our concern here)

    # Calculate annual impact based on billing cycle
    cycles_per_year = Decimal("365") / Decimal(subscription.billing_cycle_days)
    annual_impact = (delta * cycles_per_year).quantize(Decimal("0.01"))

    hike = PriceHike(
        id=str(uuid4()),
        subscription_id=subscription_id,
        user_id=user_id,
        previous_amount=subscription.amount_baseline,
        new_amount=new_transaction.amount,
        delta=delta,
        annual_impact=annual_impact,
        transaction_id=new_transaction.id,
    )

    # Persist
    db.add(
        PriceHikeModel(
            id=hike.id,
            subscription_id=hike.subscription_id,
            user_id=hike.user_id,
            previous_amount=hike.previous_amount,
            new_amount=hike.new_amount,
            delta=hike.delta,
            annual_impact=hike.annual_impact,
            transaction_id=hike.transaction_id,
        )
    )

    # Update subscription baseline to new amount
    subscription.amount_baseline = new_transaction.amount

    logger.info(
        "Price hike detected for subscription %s: $%s → $%s (Δ$%s, annual impact $%s)",
        subscription_id,
        hike.previous_amount,
        hike.new_amount,
        hike.delta,
        hike.annual_impact,
    )
    return hike
