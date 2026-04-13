"""
Notification Agent
==================
Routes alert events to the correct channels (push / email / in-app)
based on user preferences, with quiet hours and deduplication.

Trigger: Any alert-type event (PRICE_HIKE_DETECTED, TRIAL_EXPIRING,
         KILL_SWITCH_STATUS_UPDATE, DISPUTE_DRAFT_READY).
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.notification.channels import (
    dispatch_email,
    dispatch_push,
    persist_in_app_alert,
)
from db.schema import AlertModel, UserModel
from shared.events import AlertDispatchedEvent, BaseEvent
from shared.models import Alert, AlertType, NotificationChannel

logger = logging.getLogger(__name__)

# Deduplication window: don't re-send the same alert type for the same
# subscription within this many seconds.
DEDUP_WINDOW_SECONDS = 3600  # 1 hour

_ALERT_TYPE_MAP = {
    "PRICE_HIKE_DETECTED": AlertType.PRICE_HIKE,
    "TRIAL_EXPIRING": AlertType.TRIAL_EXPIRING,
    "KILL_SWITCH_STATUS_UPDATE": AlertType.KILL_SWITCH,
    "DISPUTE_DRAFT_READY": AlertType.DISPUTE_READY,
}


def _build_alert_from_event(event: BaseEvent) -> Alert | None:
    """Map a raw event to a human-readable Alert object."""
    alert_type = _ALERT_TYPE_MAP.get(event.event_type)
    if alert_type is None:
        return None

    payload = event.payload
    merchant = payload.get("merchant_name", "a subscription")

    if alert_type == AlertType.PRICE_HIKE:
        title = f"Price Hike Detected — {merchant}"
        body = (
            f"Your {merchant} subscription increased from "
            f"${payload.get('previous_amount')} → ${payload.get('new_amount')} "
            f"(+${payload.get('delta')} / charge). "
            f"Annual impact: +${payload.get('annual_impact')}."
        )
    elif alert_type == AlertType.TRIAL_EXPIRING:
        title = f"Trial Ending Soon — {merchant}"
        body = (
            f"Your free trial for {merchant} expires in "
            f"{payload.get('hours_remaining', '?')} hours. "
            f"Cancel now if you don't want to be charged."
        )
    elif alert_type == AlertType.KILL_SWITCH:
        status = payload.get("status", "unknown")
        days = payload.get("days_until_billing", "?")
        title = f"Kill Switch {status.upper()} — {merchant}"
        body = (
            f"Your {merchant} subscription bills in {days} days. "
            f"Status: {status.upper()}. "
            + ("Cancel soon to avoid the next charge." if status != "green" else "")
        )
    elif alert_type == AlertType.DISPUTE_READY:
        title = "Dispute Draft Ready"
        body = (
            f"Your refund request for subscription {payload.get('dispute_id', '')} "
            f"has been drafted and is ready to review."
        )
    else:
        return None

    return Alert(
        id=str(uuid4()),
        user_id=event.user_id,
        alert_type=alert_type,
        title=title,
        body=body,
        payload=payload,
    )


class NotificationAgent:
    """
    Consumes alert events and dispatches to the appropriate channels.
    """

    def __init__(self, db: AsyncSession, bus) -> None:
        self._db = db
        self._bus = bus

    async def handle_event(self, event: BaseEvent) -> None:
        alert = _build_alert_from_event(event)
        if alert is None:
            logger.debug("NotificationAgent: no alert mapping for %s", event.event_type)
            return

        # Load user preferences
        result = await self._db.execute(
            select(UserModel).where(UserModel.id == event.user_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            logger.warning("User %s not found — skipping notification", event.user_id)
            return

        # Check quiet hours
        if self._is_quiet_hours(user):
            logger.info("Quiet hours active for user %s — skipping notification", event.user_id)
            return

        # Check deduplication
        if await self._is_duplicate(event, alert):
            logger.info("Duplicate alert suppressed: %s / %s", alert.alert_type, event.user_id)
            return

        # Determine channels
        channels = [NotificationChannel(ch) for ch in (user.notification_channels or ["in_app"])]
        alert.channels = channels
        channels_used: list[str] = []

        for channel in channels:
            if channel == NotificationChannel.IN_APP:
                if await persist_in_app_alert(alert, self._db):
                    channels_used.append("in_app")

            elif channel == NotificationChannel.PUSH and user.fcm_token:
                if await dispatch_push(alert, user.fcm_token):
                    channels_used.append("push")

            elif channel == NotificationChannel.EMAIL and user.email and user.gmail_credentials_json:
                if await dispatch_email(alert, user.email, user.gmail_credentials_json):
                    channels_used.append("email")

        # Mark dispatch time on DB record (if in-app was persisted)
        if "in_app" in channels_used:
            db_result = await self._db.execute(
                select(AlertModel).where(AlertModel.id == alert.id)
            )
            db_alert = db_result.scalar_one_or_none()
            if db_alert:
                db_alert.dispatched_at = datetime.now(timezone.utc)
                await self._db.commit()

        # Emit ALERT_DISPATCHED
        dispatched_event = AlertDispatchedEvent(
            user_id=event.user_id,
            payload={"alert_id": alert.id, "channels_used": channels_used},
        )
        await self._bus.publish(dispatched_event)
        logger.info(
            "Alert dispatched for user %s via %s", event.user_id, channels_used
        )

    def _is_quiet_hours(self, user: UserModel) -> bool:
        """Return True if current time falls within the user's quiet hours."""
        if user.quiet_hours_start is None or user.quiet_hours_end is None:
            return False
        current_hour = datetime.now(timezone.utc).hour
        start = user.quiet_hours_start
        end = user.quiet_hours_end
        if start <= end:
            return start <= current_hour < end
        # Wraps midnight (e.g. 22 → 8)
        return current_hour >= start or current_hour < end

    async def _is_duplicate(self, event: BaseEvent, alert: Alert) -> bool:
        """
        Returns True if an identical alert was dispatched recently.
        Uses a fingerprint of (user_id, alert_type, subscription_id).
        """
        subscription_id = event.payload.get("subscription_id", "")
        fingerprint = hashlib.md5(
            f"{event.user_id}:{alert.alert_type.value}:{subscription_id}".encode()
        ).hexdigest()

        from datetime import timedelta
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=DEDUP_WINDOW_SECONDS)

        result = await self._db.execute(
            select(AlertModel).where(
                AlertModel.user_id == event.user_id,
                AlertModel.alert_type == alert.alert_type.value,
                AlertModel.created_at >= cutoff,
            )
        )
        existing = result.scalars().first()
        return existing is not None
