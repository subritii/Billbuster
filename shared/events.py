"""
Event type definitions for the Redis Streams event bus.
Each event has a typed payload and a canonical stream name.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Event stream names
# ---------------------------------------------------------------------------

STREAM_MAIN = "billbuster:events"
STREAM_ALERTS = "billbuster:alerts"

# Consumer group names
GROUP_ORCHESTRATOR = "orchestrator"
GROUP_NOTIFICATION = "notification_agent"


# ---------------------------------------------------------------------------
# Base event
# ---------------------------------------------------------------------------

class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    user_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    payload: dict[str, Any] = Field(default_factory=dict)

    def to_redis_fields(self) -> dict[str, str]:
        """Serialize to flat string dict for Redis XADD."""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "user_id": self.user_id,
            "timestamp": self.timestamp.isoformat(),
            "payload": self.model_dump_json(),
        }

    @classmethod
    def from_redis_fields(cls, fields: dict[bytes, bytes]) -> "BaseEvent":
        """Deserialize from Redis XREAD response."""
        import json
        decoded = {k.decode(): v.decode() for k, v in fields.items()}
        payload_raw = json.loads(decoded["payload"])
        return cls(**payload_raw)


# ---------------------------------------------------------------------------
# Typed event payloads
# ---------------------------------------------------------------------------

class TransactionsIngestedEvent(BaseEvent):
    event_type: str = "TRANSACTIONS_INGESTED"
    # payload keys: transaction_ids (list[str]), email_event_ids (list[str])


class SubscriptionClassifiedEvent(BaseEvent):
    event_type: str = "SUBSCRIPTION_CLASSIFIED"
    # payload keys: subscription_id, merchant_name, category, cancel_url


class PriceHikeDetectedEvent(BaseEvent):
    event_type: str = "PRICE_HIKE_DETECTED"
    # payload keys: price_hike_id, subscription_id, previous_amount, new_amount, delta, annual_impact


class KillSwitchStatusUpdateEvent(BaseEvent):
    event_type: str = "KILL_SWITCH_STATUS_UPDATE"
    # payload keys: subscription_id, status (green/yellow/red), days_until_billing


class TrialExpiringEvent(BaseEvent):
    event_type: str = "TRIAL_EXPIRING"
    # payload keys: subscription_id, merchant_name, trial_end_date, hours_remaining


class DisputeInitiatedEvent(BaseEvent):
    event_type: str = "DISPUTE_INITIATED"
    # payload keys: dispute_id, subscription_id, transaction_id


class DisputeDraftReadyEvent(BaseEvent):
    event_type: str = "DISPUTE_DRAFT_READY"
    # payload keys: dispute_id, draft_subject, draft_body_preview


class AlertDispatchedEvent(BaseEvent):
    event_type: str = "ALERT_DISPATCHED"
    # payload keys: alert_id, channels_used


# ---------------------------------------------------------------------------
# Event type registry for deserialization
# ---------------------------------------------------------------------------

EVENT_TYPE_MAP: dict[str, type[BaseEvent]] = {
    "TRANSACTIONS_INGESTED": TransactionsIngestedEvent,
    "SUBSCRIPTION_CLASSIFIED": SubscriptionClassifiedEvent,
    "PRICE_HIKE_DETECTED": PriceHikeDetectedEvent,
    "KILL_SWITCH_STATUS_UPDATE": KillSwitchStatusUpdateEvent,
    "TRIAL_EXPIRING": TrialExpiringEvent,
    "DISPUTE_INITIATED": DisputeInitiatedEvent,
    "DISPUTE_DRAFT_READY": DisputeDraftReadyEvent,
    "ALERT_DISPATCHED": AlertDispatchedEvent,
}


def deserialize_event(fields: dict[bytes, bytes]) -> BaseEvent:
    """Deserialize a Redis stream message into a typed event."""
    import json
    decoded = {k.decode(): v.decode() for k, v in fields.items()}
    event_type = decoded.get("event_type", "")
    payload = json.loads(decoded.get("payload", "{}"))
    cls = EVENT_TYPE_MAP.get(event_type, BaseEvent)
    return cls(**payload)
