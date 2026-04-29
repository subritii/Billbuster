"""
Dispute routes:
  POST /disputes/initiate     — trigger Refund Recoup Agent
  GET  /disputes/:id          — get dispute status + draft
  POST /disputes/:id/send     — send dispute email via Gmail
"""
from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.middleware.auth import get_current_user
from db.schema import DisputeModel, UserModel
from db.session import get_db_session
from shared.events import DisputeInitiatedEvent

router = APIRouter(prefix="/disputes", tags=["disputes"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class InitiateDisputeRequest(BaseModel):
    subscription_id: str
    transaction_id: str
    additional_context: str = ""


class DisputeResponse(BaseModel):
    id: str
    subscription_id: str
    transaction_id: str
    status: str
    draft_email_subject: str | None
    draft_email_body: str | None
    evidence_summary: str | None
    created_at: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/initiate", response_model=DisputeResponse, status_code=201)
async def initiate_dispute(
    body: InitiateDisputeRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a dispute record and publish DISPUTE_INITIATED to trigger the Refund Recoup Agent."""
    from db.schema import SubscriptionModel
    sub_check = await db.execute(
        select(SubscriptionModel).where(
            SubscriptionModel.id == body.subscription_id,
            SubscriptionModel.user_id == current_user.id,
        )
    )
    if sub_check.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    dispute = DisputeModel(
        id=str(uuid4()),
        user_id=current_user.id,
        subscription_id=body.subscription_id,
        transaction_id=body.transaction_id,
        status="initiated",
    )
    db.add(dispute)
    await db.commit()
    await db.refresh(dispute)

    # Publish event to the bus — Refund Recoup Agent will pick it up
    from shared.bus import get_bus
    bus = get_bus()
    await bus.connect()
    event = DisputeInitiatedEvent(
        user_id=current_user.id,
        payload={
            "dispute_id": dispute.id,
            "subscription_id": body.subscription_id,
            "transaction_id": body.transaction_id,
            "additional_context": body.additional_context,
        },
    )
    await bus.publish(event)

    return _to_response(dispute)


@router.get("", response_model=list[DisputeResponse])
async def list_disputes(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    result = await db.execute(
        select(DisputeModel)
        .where(DisputeModel.user_id == current_user.id)
        .order_by(DisputeModel.created_at.desc())
    )
    return [_to_response(d) for d in result.scalars().all()]


@router.get("/{dispute_id}", response_model=DisputeResponse)
async def get_dispute(
    dispute_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    result = await db.execute(
        select(DisputeModel).where(
            DisputeModel.id == dispute_id,
            DisputeModel.user_id == current_user.id,
        )
    )
    dispute = result.scalar_one_or_none()
    if dispute is None:
        raise HTTPException(status_code=404, detail="Dispute not found")
    return _to_response(dispute)


@router.post("/{dispute_id}/send")
async def send_dispute(
    dispute_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Send the dispute email draft via Gmail."""
    result = await db.execute(
        select(DisputeModel).where(
            DisputeModel.id == dispute_id,
            DisputeModel.user_id == current_user.id,
        )
    )
    dispute = result.scalar_one_or_none()
    if dispute is None:
        raise HTTPException(status_code=404, detail="Dispute not found")
    if dispute.status not in ("draft_ready",):
        raise HTTPException(
            status_code=400, detail="Dispute draft is not ready to send"
        )
    if not current_user.gmail_credentials_json:
        raise HTTPException(status_code=400, detail="Gmail not connected")

    # Find vendor email from subscription (best effort)
    from db.schema import SubscriptionModel
    sub_result = await db.execute(
        select(SubscriptionModel).where(SubscriptionModel.id == dispute.subscription_id)
    )
    sub = sub_result.scalar_one_or_none()
    merchant_name = sub.merchant_name if sub else "Support Team"

    from agents.notification.channels import dispatch_email
    from shared.models import Alert, AlertType
    from uuid import uuid4

    alert = Alert(
        id=str(uuid4()),
        user_id=current_user.id,
        alert_type=AlertType.DISPUTE_READY,
        title=dispute.draft_email_subject or f"Refund Request — {merchant_name}",
        body=dispute.draft_email_body or "",
        payload={"dispute_id": dispute_id},
    )

    # For a real implementation, you'd look up the vendor support email
    # For now, send to the user's own email as a confirmation copy
    await dispatch_email(alert, current_user.email, current_user.gmail_credentials_json)

    dispute.status = "sent"
    await db.commit()

    return {"status": "sent", "dispute_id": dispute_id}


@router.delete("/{dispute_id}", status_code=204)
async def cancel_dispute(
    dispute_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Cancel and delete a dispute that hasn't been sent yet."""
    result = await db.execute(
        select(DisputeModel).where(
            DisputeModel.id == dispute_id,
            DisputeModel.user_id == current_user.id,
        )
    )
    dispute = result.scalar_one_or_none()
    if dispute is None:
        raise HTTPException(status_code=404, detail="Dispute not found")
    if dispute.status == "sent":
        raise HTTPException(status_code=400, detail="Cannot cancel a dispute that has already been sent")
    await db.delete(dispute)
    await db.commit()


def _to_response(dispute: DisputeModel) -> DisputeResponse:
    return DisputeResponse(
        id=dispute.id,
        subscription_id=dispute.subscription_id,
        transaction_id=dispute.transaction_id,
        status=dispute.status,
        draft_email_subject=dispute.draft_email_subject,
        draft_email_body=dispute.draft_email_body,
        evidence_summary=dispute.evidence_summary,
        created_at=dispute.created_at.isoformat(),
    )
