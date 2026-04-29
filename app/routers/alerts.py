"""
Alert routes:
  GET   /alerts               — list active alerts for current user
  PATCH /alerts/preferences   — update notification preferences
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.middleware.auth import get_current_user
from db.schema import AlertModel, UserModel
from db.session import get_db_session

router = APIRouter(prefix="/alerts", tags=["alerts"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class AlertResponse(BaseModel):
    id: str
    alert_type: str
    title: str
    body: str
    payload: dict
    channels: list[str]
    dispatched_at: str | None
    read_at: str | None
    created_at: str


class NotificationPreferencesRequest(BaseModel):
    channels: list[str] | None = None  # ["push", "email", "in_app"]
    quiet_hours_start: int | None = None
    quiet_hours_end: int | None = None
    fcm_token: str | None = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("", response_model=list[AlertResponse])
async def list_alerts(
    unread_only: bool = False,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    query = select(AlertModel).where(AlertModel.user_id == current_user.id)
    if unread_only:
        query = query.where(AlertModel.read_at.is_(None))
    query = query.order_by(AlertModel.created_at.desc()).limit(50)

    result = await db.execute(query)
    alerts = result.scalars().all()
    return [_to_response(a) for a in alerts]


@router.patch("/{alert_id}/read")
async def mark_read(
    alert_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    result = await db.execute(
        select(AlertModel).where(
            AlertModel.id == alert_id,
            AlertModel.user_id == current_user.id,
        )
    )
    alert = result.scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.read_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "read"}


@router.patch("/{alert_id}/unread")
async def mark_unread(
    alert_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    result = await db.execute(
        select(AlertModel).where(
            AlertModel.id == alert_id,
            AlertModel.user_id == current_user.id,
        )
    )
    alert = result.scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.read_at = None
    await db.commit()
    return {"status": "unread"}


@router.patch("/preferences")
async def update_preferences(
    body: NotificationPreferencesRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if body.channels is not None:
        valid = {"push", "email", "in_app"}
        if not all(ch in valid for ch in body.channels):
            raise HTTPException(status_code=400, detail=f"Invalid channel. Must be one of: {valid}")
        current_user.notification_channels = body.channels
    if body.quiet_hours_start is not None:
        current_user.quiet_hours_start = body.quiet_hours_start
    if body.quiet_hours_end is not None:
        current_user.quiet_hours_end = body.quiet_hours_end
    if body.fcm_token is not None:
        current_user.fcm_token = body.fcm_token
    await db.commit()
    return {"status": "updated"}


def _to_response(alert: AlertModel) -> AlertResponse:
    return AlertResponse(
        id=alert.id,
        alert_type=alert.alert_type,
        title=alert.title,
        body=alert.body,
        payload=alert.payload or {},
        channels=alert.channels or [],
        dispatched_at=alert.dispatched_at.isoformat() if alert.dispatched_at else None,
        read_at=alert.read_at.isoformat() if alert.read_at else None,
        created_at=alert.created_at.isoformat(),
    )
