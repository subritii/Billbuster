"""
Follow-Up Tracker Agent
=======================
Monitors Gmail for replies to dispute threads.
Escalates to chargeback if merchant refuses refund or ignores for 72 hours.
"""

from __future__ import annotations

import logging
import json
from datetime import datetime, timezone, timedelta
from typing import Any

import anthropic
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.follow_up.escalation import ESCALATION_SYSTEM, ESCALATION_USER
from db.schema import DisputeModel, UserModel
from shared.config import get_settings
from shared.events import DisputeDraftReadyEvent, BaseEvent
from shared.models import DisputeStatus, AlertType, Alert

logger = logging.getLogger(__name__)

class FollowUpAgent:
    def __init__(self, db: AsyncSession, bus) -> None:
        self._db = db
        self._bus = bus
        self._client = anthropic.AsyncAnthropic(api_key=get_settings().anthropic_api_key)
        self._model = get_settings().claude_model

    async def run(self, user_id: str) -> None:
        """Triggered via cron/Orchestrator to check sent disputes."""
        logger.info("FollowUpAgent running for user: %s", user_id)
        
        # 1. Fetch disputes that are 'sent' and not yet escalated
        result = await self._db.execute(
            select(DisputeModel).where(
                DisputeModel.user_id == user_id,
                DisputeModel.status == "sent",
                DisputeModel.escalation_status == "none"
            )
        )
        disputes = result.scalars().all()
        
        # NOTE: In a real system we would query the Gmail API using gmail_message_id thread replies
        # For demonstration context, we'll mock the check
        for dispute in disputes:
            # Fake a merchant response after 1 day or timeout after 3 days
            now = datetime.now(timezone.utc)
            days_passed = (now - dispute.updated_at).days if dispute.updated_at else 0
            
            # Simple mock logic
            if days_passed > 3:
                await self._escalate_to_chargeback(dispute, "No response from merchant after 72 hours.")
            else:
                # If we had real email contents, we'd pass it to the Claude escalation logic
                # mock_merchant_reply = "We cannot refund your subscription per our Terms of Service."
                pass

        await self._db.commit()

    async def _evaluate_merchant_reply(self, dispute: DisputeModel, reply_body: str) -> dict[str, Any]:
        prompt = ESCALATION_USER.format(
            original_draft=dispute.draft_email_body or "N/A",
            merchant_reply=reply_body
        )

        response = await self._client.messages.create(
            model=self._model,
            max_tokens=256,
            system=ESCALATION_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )

        raw = response.content[0].text.strip()
        try:
            return json.loads(raw)
        except Exception:
            return {"escalation_decision": "pending", "reasoning": "Could not parse."}

    async def _escalate_to_chargeback(self, dispute: DisputeModel, reason: str):
        dispute.escalation_status = "chargeback_ready"
        dispute.status = "chargeback_ready"
        logger.info("Dispute %s escalated to chargeback: %s", dispute.id, reason)
        
        # Notify user that chargeback is ready
        from uuid import uuid4
        alert = Alert(
            id=str(uuid4()),
            user_id=dispute.user_id,
            alert_type=AlertType.DISPUTE_READY,
            title="Chargeback Ready for Dispute",
            body=f"Your dispute has been escalated. Reason: {reason}. Click here to proceed with your bank.",
            payload={"dispute_id": dispute.id}
        )
        # We would dispatch using notification agent
