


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

from groq import AsyncGroq
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.ghost_detector.prompts import (
    BATCH_MERCHANT_DECODE_USER,
    MERCHANT_DECODE_SYSTEM,
    SUBSCRIPTION_DETECT_SYSTEM,
    SUBSCRIPTION_DETECT_USER,
    EMAIL_SUBSCRIPTION_SYSTEM,
    EMAIL_SUBSCRIPTION_USER,
)
from db.schema import SubscriptionModel, TransactionModel, EmailEventModel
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
        settings = get_settings()
        self._client = AsyncGroq(api_key=settings.groq_api_key)
        self._groq_model = "llama-3.3-70b-versatile"

    async def run(self, user_id: str, transaction_ids: list[str], email_event_ids: list[str] | None = None) -> None:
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
            if not sub_info.get("is_subscription") or sub_info.get("confidence", 0) < 0.7:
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

        # Also classify from emails
        if email_event_ids:
            await self._classify_from_emails(user_id, email_event_ids)

    async def _classify_from_emails(self, user_id: str, email_event_ids: list[str]) -> None:
        """Classify subscriptions from email receipts using Claude."""
        result = await self._db.execute(
            select(EmailEventModel).where(
                EmailEventModel.id.in_(email_event_ids),
                EmailEventModel.user_id == user_id,
                EmailEventModel.is_subscription_related == True,
            )
        )
        emails = result.scalars().all()
        logger.info("Classifying %d subscription-related emails for user %s", len(emails), user_id)

        for email in emails:
            try:
                prompt = EMAIL_SUBSCRIPTION_USER.format(
                    subject=email.subject,
                    sender=email.sender,
                    date=email.received_at.isoformat(),
                    body=email.body_text[:3000],
                )
                response = await self._client.chat.completions.create(
                    model=self._groq_model,
                    messages=[{"role": "system", "content": EMAIL_SUBSCRIPTION_SYSTEM}, {"role": "user", "content": prompt}],
                    temperature=0,
                )
                raw = response.choices[0].message.content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                info = json.loads(raw)

                if not info.get("is_subscription") or info.get("confidence", 0) < 0.5:
                    continue

                merchant_name = info.get("merchant_name", "Unknown")
                amount = info.get("amount")
                billing_cycle_days = info.get("billing_cycle_days", 30)
                category_str = info.get("category", "unknown")
                cancel_url = info.get("cancel_url")
                is_trial = info.get("is_trial", False)

                # Parse dates
                from datetime import timedelta
                next_billing_date = None
                trial_end_date = None
                if info.get("next_billing_date"):
                    try:
                        from datetime import datetime as dt
                        next_billing_date = dt.fromisoformat(info["next_billing_date"].replace("Z", "+00:00"))
                    except (ValueError, TypeError):
                        pass
                if info.get("trial_end_date"):
                    try:
                        from datetime import datetime as dt
                        trial_end_date = dt.fromisoformat(info["trial_end_date"].replace("Z", "+00:00"))
                    except (ValueError, TypeError):
                        pass

                # Upsert subscription (keyed by merchant_name to avoid duplicates from emails)
                existing = await self._db.execute(
                    select(SubscriptionModel).where(
                        SubscriptionModel.user_id == user_id,
                        SubscriptionModel.merchant_name == merchant_name,
                    )
                )
                subscription = existing.scalar_one_or_none()

                if subscription is None:
                    subscription = SubscriptionModel(
                        id=str(uuid4()),
                        user_id=user_id,
                        merchant_raw=merchant_name,
                        merchant_name=merchant_name,
                        category=category_str,
                        cancel_url=cancel_url,
                        amount_baseline=Decimal(str(amount)) if amount else Decimal("0"),
                        billing_cycle_days=billing_cycle_days,
                        is_trial=is_trial,
                        trial_end_date=trial_end_date,
                        next_billing_date=next_billing_date or (
                            email.received_at + timedelta(days=billing_cycle_days or 30)
                            if email.received_at else None
                        ),
                        last_billed_date=email.received_at,
                    )
                    self._db.add(subscription)
                    await self._db.commit()
                    logger.info("Email-classified subscription: %s ($%s)", merchant_name, amount)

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
                else:
                    logger.info("Subscription already exists for %s, skipping", merchant_name)

            except (json.JSONDecodeError, Exception) as exc:
                logger.warning("Failed to classify email %s: %s", email.id, exc)
                await self._db.rollback()
                continue

    async def _batch_decode_merchants(
        self, merchant_raws: list[str]
    ) -> dict[str, dict]:
        """Decode multiple merchant strings in a single Gemini call."""
        merchant_list = "\n".join(merchant_raws)
        prompt = MERCHANT_DECODE_SYSTEM + "\n\n" + BATCH_MERCHANT_DECODE_USER.format(merchant_list=merchant_list)

        response = await self._client.chat.completions.create(
            model=self._groq_model,
            messages=[{"role": "system", "content": MERCHANT_DECODE_SYSTEM}, {"role": "user", "content": prompt}],
            temperature=0,
        )
        raw = response.choices[0].message.content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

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

        response = await self._client.chat.completions.create(
            model=self._groq_model,
            messages=[{"role": "system", "content": SUBSCRIPTION_DETECT_SYSTEM}, {"role": "user", "content": prompt}],
            temperature=0,
        )
        raw = response.choices[0].message.content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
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
        amount_baseline = sorted_txns[0].amount  # Earliest charge = original price for hike detection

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
