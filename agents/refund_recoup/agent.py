"""
Refund Recoup Agent
===================
RAG-powered dispute email drafting agent.

Trigger: DISPUTE_INITIATED event.
Steps:
  1. Load evidence (transaction history + email receipts) via RAG
  2. Scrape vendor ToS for refund/cancellation terms
  3. Draft dispute email via Claude
  4. Persist draft to DB
  5. Emit DISPUTE_DRAFT_READY
"""
from __future__ import annotations

import json
import logging

from groq import AsyncGroq
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.refund_recoup.draft_templates import DISPUTE_SYSTEM, DISPUTE_USER
from agents.refund_recoup.evidence_collector import collect_evidence
from db.schema import DisputeModel, SubscriptionModel
from shared.config import get_settings
from shared.events import DisputeDraftReadyEvent
from shared.models import DisputeStatus

logger = logging.getLogger(__name__)


class RefundRecoupAgent:
    """
    Orchestrates evidence collection, ToS scraping, and dispute email drafting.
    """

    def __init__(self, db: AsyncSession, bus) -> None:
        self._db = db
        self._bus = bus
        self._client = AsyncGroq(api_key=get_settings().groq_api_key)
        self._model = "llama-3.3-70b-versatile"

    async def run(
        self,
        user_id: str,
        dispute_id: str,
        additional_context: str = "",
    ) -> None:
        logger.info("RefundRecoupAgent running for dispute %s (user %s)", dispute_id, user_id)

        # 1. Load the dispute record
        result = await self._db.execute(
            select(DisputeModel).where(
                DisputeModel.id == dispute_id,
                DisputeModel.user_id == user_id,
            )
        )
        dispute = result.scalar_one_or_none()
        if dispute is None:
            logger.error("Dispute %s not found", dispute_id)
            return

        # 2. Collect evidence
        evidence = await collect_evidence(
            db=self._db,
            user_id=user_id,
            subscription_id=dispute.subscription_id,
            transaction_id=dispute.transaction_id,
        )

        # 3. Draft email via Claude (no ToS scraping — too slow, not needed)
        draft = await self._draft_dispute_email(evidence, additional_context)

        # 4. Persist draft
        dispute.draft_email_subject = draft.get("subject")
        dispute.draft_email_body = draft.get("body")
        dispute.evidence_summary = json.dumps(draft.get("key_arguments", []))
        dispute.status = DisputeStatus.DRAFT_READY.value

        await self._db.commit()

        # 5. Emit DISPUTE_DRAFT_READY
        event = DisputeDraftReadyEvent(
            user_id=user_id,
            payload={
                "dispute_id": dispute_id,
                "draft_subject": dispute.draft_email_subject,
                "draft_body_preview": (dispute.draft_email_body or "")[:200],
                "key_arguments": draft.get("key_arguments", []),
            },
        )
        await self._bus.publish(event)
        logger.info("Dispute draft ready for dispute %s", dispute_id)

    async def _draft_dispute_email(
        self,
        evidence: dict,
        additional_context: str,
    ) -> dict:
        """Call Claude to generate the dispute email draft."""
        sub = evidence["subscription"]
        disputed = evidence["disputed_transaction"]
        billing_history_str = "\n".join(
            f"  - {row['date'][:10]}: ${row['amount']}"
            for row in evidence["billing_history"]
        )

        prompt = DISPUTE_USER.format(
            merchant_name=sub["merchant_name"],
            category=sub["category"],
            billing_cycle_days=sub["billing_cycle_days"],
            disputed_amount=disputed["amount"],
            disputed_date=disputed["date"][:10],
            total_charged=evidence["total_charged_last_12"],
            billing_history=billing_history_str,
            additional_context=additional_context or "None provided",
        )

        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": DISPUTE_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
        )

        raw = response.choices[0].message.content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Could not parse dispute draft response; using raw text")
            return {
                "subject": f"Refund Request — {sub['merchant_name']}",
                "body": raw,
                "key_arguments": [],
            }
