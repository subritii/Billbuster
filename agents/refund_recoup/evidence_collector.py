"""
Evidence Collector — gathers transaction history + email receipts
to build a strong dispute evidence package.
"""
from __future__ import annotations

import logging
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import EmailEventModel, SubscriptionModel, TransactionModel

logger = logging.getLogger(__name__)


async def collect_evidence(
    db: AsyncSession,
    user_id: str,
    subscription_id: str,
    transaction_id: str,
) -> dict:
    """
    Returns a structured dict with:
    - subscription details
    - disputed transaction
    - billing history (last 12 charges)
    - relevant email receipts
    """
    # Load subscription
    sub_result = await db.execute(
        select(SubscriptionModel).where(
            SubscriptionModel.id == subscription_id,
            SubscriptionModel.user_id == user_id,
        )
    )
    subscription = sub_result.scalar_one_or_none()
    if subscription is None:
        raise ValueError(f"Subscription {subscription_id} not found")

    # Load disputed transaction
    txn_result = await db.execute(
        select(TransactionModel).where(
            TransactionModel.id == transaction_id,
            TransactionModel.user_id == user_id,
        )
    )
    disputed_txn = txn_result.scalar_one_or_none()
    if disputed_txn is None:
        raise ValueError(f"Transaction {transaction_id} not found")

    # Load billing history (last 12 charges from same merchant)
    history_result = await db.execute(
        select(TransactionModel)
        .where(
            TransactionModel.user_id == user_id,
            TransactionModel.merchant_raw == subscription.merchant_raw,
        )
        .order_by(TransactionModel.date.desc())
        .limit(12)
    )
    billing_history = history_result.scalars().all()

    # Load relevant emails (receipts from this merchant)
    email_result = await db.execute(
        select(EmailEventModel)
        .where(
            EmailEventModel.user_id == user_id,
            EmailEventModel.is_subscription_related == True,  # noqa: E712
        )
        .order_by(EmailEventModel.received_at.desc())
        .limit(10)
    )
    emails = email_result.scalars().all()
    # Filter for emails mentioning this merchant
    merchant_lower = subscription.merchant_name.lower()
    relevant_emails = [
        e for e in emails
        if merchant_lower in e.subject.lower() or merchant_lower in e.sender.lower()
    ]

    # Calculate total charged
    total_charged = sum(txn.amount for txn in billing_history)

    return {
        "subscription": {
            "id": subscription.id,
            "merchant_name": subscription.merchant_name,
            "merchant_raw": subscription.merchant_raw,
            "category": subscription.category,
            "amount_baseline": str(subscription.amount_baseline),
            "billing_cycle_days": subscription.billing_cycle_days,
            "cancel_url": subscription.cancel_url,
        },
        "disputed_transaction": {
            "id": disputed_txn.id,
            "date": disputed_txn.date.isoformat(),
            "amount": str(disputed_txn.amount),
            "merchant_raw": disputed_txn.merchant_raw,
        },
        "billing_history": [
            {
                "date": txn.date.isoformat(),
                "amount": str(txn.amount),
            }
            for txn in billing_history
        ],
        "total_charged_last_12": str(total_charged),
        "relevant_emails": [
            {
                "subject": e.subject,
                "sender": e.sender,
                "received_at": e.received_at.isoformat(),
                "is_receipt": e.is_receipt,
            }
            for e in relevant_emails[:5]
        ],
    }
