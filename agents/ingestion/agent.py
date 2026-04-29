"""
Ingestion Agent
===============
Pulls data from Plaid and Gmail, deduplicates, persists to DB,
and emits a TRANSACTIONS_INGESTED event onto the Redis event bus.

Trigger: Cron (every 6 hours) OR manual via API.
"""
from __future__ import annotations

import logging
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.ingestion.gmail_client import fetch_subscription_emails
from agents.ingestion.plaid_client import fetch_transactions
from db.schema import EmailEventModel, TransactionModel
from shared.events import TransactionsIngestedEvent
from shared.models import EmailEvent, Transaction

logger = logging.getLogger(__name__)


class IngestionAgent:
    """
    Fetches, deduplicates, and persists transactions + emails.
    Publishes TRANSACTIONS_INGESTED when done.
    """

    def __init__(self, db: AsyncSession, bus) -> None:
        self._db = db
        self._bus = bus  # EventBus instance

    async def run(self, user_id: str, plaid_access_token: str, gmail_credentials_json: str) -> None:
        logger.info("IngestionAgent starting for user %s", user_id)

        # 1. Fetch raw data
        transactions = await self._fetch_transactions(user_id, plaid_access_token)
        try:
            emails = await self._fetch_emails(user_id, gmail_credentials_json)
        except Exception as exc:
            logger.warning("Gmail fetch failed (token may be expired) — proceeding with Plaid only: %s", exc)
            emails = []

        # 2. Persist (deduplicate by Plaid ID / Gmail message ID)
        new_txn_ids = await self._persist_transactions(transactions)
        new_email_ids = await self._persist_emails(emails)

        await self._db.commit()
        logger.info(
            "Persisted %d new transactions, %d new emails for user %s",
            len(new_txn_ids), len(new_email_ids), user_id,
        )

        # 3. Emit event
        event = TransactionsIngestedEvent(
            user_id=user_id,
            payload={
                "transaction_ids": new_txn_ids,
                "email_event_ids": new_email_ids,
            },
        )
        await self._bus.publish(event)
        logger.info("Published TRANSACTIONS_INGESTED for user %s", user_id)

    async def _fetch_transactions(
        self, user_id: str, access_token: str
    ) -> list[Transaction]:
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, fetch_transactions, access_token, user_id
        )

    async def _fetch_emails(
        self, user_id: str, credentials_json: str
    ) -> list[EmailEvent]:
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, fetch_subscription_emails, credentials_json, user_id
        )

    async def _persist_transactions(self, transactions: list[Transaction]) -> list[str]:
        """Insert new transactions; skip duplicates. Returns IDs of newly inserted rows."""
        new_ids: list[str] = []
        for txn in transactions:
            existing = await self._db.execute(
                select(TransactionModel).where(
                    TransactionModel.plaid_transaction_id == txn.plaid_transaction_id
                )
            )
            if existing.scalar_one_or_none():
                continue  # Already in DB

            row = TransactionModel(
                id=txn.id or str(uuid4()),
                user_id=txn.user_id,
                merchant_raw=txn.merchant_raw,
                merchant_name=txn.merchant_name,
                amount=txn.amount,
                currency=txn.currency,
                date=txn.date,
                account_id=txn.account_id,
                plaid_transaction_id=txn.plaid_transaction_id,
                is_recurring=txn.is_recurring,
                metadata_=txn.metadata,
            )
            self._db.add(row)
            new_ids.append(row.id)
        return new_ids

    async def _persist_emails(self, emails: list[EmailEvent]) -> list[str]:
        """Insert new email events; skip duplicates. Returns IDs of newly inserted rows."""
        new_ids: list[str] = []
        for email in emails:
            existing = await self._db.execute(
                select(EmailEventModel).where(
                    EmailEventModel.gmail_message_id == email.gmail_message_id
                )
            )
            if existing.scalar_one_or_none():
                continue

            row = EmailEventModel(
                id=email.id,
                user_id=email.user_id,
                gmail_message_id=email.gmail_message_id,
                subject=email.subject,
                sender=email.sender,
                body_text=email.body_text,
                received_at=email.received_at,
                labels=email.labels,
                is_receipt=email.is_receipt,
                is_subscription_related=email.is_subscription_related,
            )
            self._db.add(row)
            new_ids.append(row.id)
        return new_ids
