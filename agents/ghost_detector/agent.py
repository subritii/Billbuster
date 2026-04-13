


"""
Ghost Plan Detector Agent
=========================
Decodes cryptic merchant strings (e.g. "BODi*" → Beachbody) using Claude,
classifies subscription category, infers billing cycle, and persists
a Subscription record. Emits SUBSCRIPTION_CLASSIFIED.

Trigger: TRANSACTIONS_INGESTED event.
"""
from __future__ import annotations

import json
import logging
from decimal import Decimal
from uuid import uuid4

import anthropic
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.ghost_detector.prompts import (
    BATCH_MERCHANT_DECODE_USER,
    MERCHANT_DECODE_SYSTEM,
    SUBSCRIPTION_DETECT_SYSTEM,
    SUBSCRIPTION_DETECT_USER,
)
from db.schema import SubscriptionModel, TransactionModel
from shared.config import get_settings
from shared.events import SubscriptionClassifiedEvent
from shared.models import SubscriptionCategory

logger = logging.getLogger(__name__)


class GhostPlanDetector:
    """
    1. Groups new transactions by merchant_raw.
    2. Calls Claude to decode each unique merchant.
    3. Determines if each merchant is a recurring subscription.
    4. Upserts Subscription records.
    5. Publishes SUBSCRIPTION_CLASSIFIED per subscription.
    """

    def __init__(self, db: AsyncSession, bus) -> None:
        self._db = db
        self._bus = bus
        self._client = anthropic.AsyncAnthropic(api_key=get_settings().anthropic_api_key)
        self._model = get_settings().claude_model

    async def run(self, user_id: str, transaction_ids: list[str]) -> None:
        logger.info(
            "GhostPlanDetector running for user %s, %d transactions",
            user_id, len(transaction_ids),
        )

        # 1. Load transactions
        result = await self._db.execute(
            select(TransactionModel).where(
                TransactionModel.id.in_(transaction_ids),
                TransactionModel.user_id == user_id,
            )
        )
        transactions = result.scalars().all()
        if not transactions:
            logger.warning("No transactions found for IDs: %s", transaction_ids)
            return

        # 2. Group by merchant_raw
        merchant_groups: dict[str, list[TransactionModel]] = {}
        for txn in transactions:
            merchant_groups.setdefault(txn.merchant_raw, []).append(txn)

        # 3. Decode all unique merchants in one LLM call
        decoded_map = await self._batch_decode_merchants(list(merchant_groups.keys()))

        # 4. For each merchant group, determine subscription status + upsert
        for merchant_raw, txns in merchant_groups.items():
            decoded = decoded_map.get(merchant_raw, {})
            merchant_name = decoded.get("merchant_name", merchant_raw)
            category_str = decoded.get("category", "unknown")
            cancel_url = decoded.get("cancel_url")

            # Check if it's a recurring subscription
            sub_info = await self._detect_subscription(merchant_name, txns)
            if not sub_info.get("is_subscription"):
                continue

            # Upsert subscription record
            subscription = await self._upsert_subscription(
                user_id=user_id,
                merchant_raw=merchant_raw,
                merchant_name=merchant_name,
                category_str=category_str,
                cancel_url=cancel_url,
                billing_cycle_days=sub_info.get("billing_cycle_days", 30),
                is_trial=sub_info.get("is_trial", False),
                txns=txns,
            )

            # Update transaction merchant_name
            for txn in txns:
                txn.merchant_name = merchant_name

            await self._db.commit()

            # Emit SUBSCRIPTION_CLASSIFIED
            event = SubscriptionClassifiedEvent(
                user_id=user_id,
                payload={
                    "subscription_id": subscription.id,
                    "merchant_name": merchant_name,
                    "category": category_str,
                    "cancel_url": cancel_url,
                },
            )
            await self._bus.publish(event)
            logger.info("Classified subscription: %s → %s", merchant_raw, merchant_name)

    async def _batch_decode_merchants(
        self, merchant_raws: list[str]
    ) -> dict[str, dict]:
        """Decode multiple merchant strings in a single Claude call."""
        merchant_list = "\n".join(merchant_raws)
        prompt = BATCH_MERCHANT_DECODE_USER.format(merchant_list=merchant_list)

        response = await self._client.messages.create(
            model=self._model,
            max_tokens=2048,
            system=MERCHANT_DECODE_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()

        try:
            items = json.loads(raw)
            return {item["merchant_raw"]: item for item in items}
        except (json.JSONDecodeError, KeyError) as exc:
            logger.warning("Failed to parse batch decode response: %s\n%s", exc, raw)
            return {}

    async def _detect_subscription(
        self, merchant_name: str, txns: list[TransactionModel]
    ) -> dict:
        """Ask Claude whether a series of transactions represents a subscription."""
        txn_list = "\n".join(
            f"- {txn.date.date()} | ${txn.amount}" for txn in sorted(txns, key=lambda t: t.date, reverse=True)
        )
        prompt = SUBSCRIPTION_DETECT_USER.format(
            merchant_name=merchant_name,
            transaction_list=txn_list,
        )

        response = await self._client.messages.create(
            model=self._model,
            max_tokens=512,
            system=SUBSCRIPTION_DETECT_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Could not parse subscription detect response: %s", raw)
            return {"is_subscription": False}

    async def _upsert_subscription(
        self,
        user_id: str,
        merchant_raw: str,
        merchant_name: str,
        category_str: str,
        cancel_url: str | None,
        billing_cycle_days: int,
        is_trial: bool,
        txns: list[TransactionModel],
    ) -> SubscriptionModel:
        """Insert or update a subscription record."""
        result = await self._db.execute(
            select(SubscriptionModel).where(
                SubscriptionModel.user_id == user_id,
                SubscriptionModel.merchant_raw == merchant_raw,
            )
        )
        subscription = result.scalar_one_or_none()

        sorted_txns = sorted(txns, key=lambda t: t.date)
        amount_baseline = sorted_txns[-1].amount  # Most recent charge

        if subscription is None:
            subscription = SubscriptionModel(
                id=str(uuid4()),
                user_id=user_id,
                merchant_raw=merchant_raw,
                merchant_name=merchant_name,
                category=category_str,
                cancel_url=cancel_url,
                amount_baseline=amount_baseline,
                billing_cycle_days=billing_cycle_days,
                is_trial=is_trial,
                last_billed_date=sorted_txns[-1].date,
            )
            self._db.add(subscription)
        else:
            subscription.merchant_name = merchant_name
            subscription.category = category_str
            subscription.cancel_url = cancel_url or subscription.cancel_url
            subscription.billing_cycle_days = billing_cycle_days
            subscription.is_trial = is_trial
            subscription.last_billed_date = sorted_txns[-1].date

        # Infer next billing date
        if subscription.last_billed_date:
            from datetime import timedelta
            subscription.next_billing_date = (
                subscription.last_billed_date + timedelta(days=billing_cycle_days)
            )

        return subscription
