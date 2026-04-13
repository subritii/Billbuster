"""
Core Pydantic data models shared across all agents.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class SubscriptionCategory(str, Enum):
    DIGITAL_SERVICE = "digital_service"
    PHYSICAL_CONTINUITY = "physical_continuity"
    SOFTWARE = "software"
    STREAMING = "streaming"
    NEWS_MEDIA = "news_media"
    FITNESS = "fitness"
    FOOD_DELIVERY = "food_delivery"
    CLOUD_STORAGE = "cloud_storage"
    UNKNOWN = "unknown"


class KillSwitchStatus(str, Enum):
    GREEN = "green"    # > 7 days to billing — safe to cancel
    YELLOW = "yellow"  # 3–7 days to billing — act soon
    RED = "red"        # < 3 days — risky, may still be charged


class DisputeStatus(str, Enum):
    INITIATED = "initiated"
    DRAFT_READY = "draft_ready"
    SENT = "sent"
    REPLIED = "replied"
    ESCALATED = "escalated"
    RESOLVED = "resolved"


class NotificationChannel(str, Enum):
    PUSH = "push"
    EMAIL = "email"
    IN_APP = "in_app"


class AlertType(str, Enum):
    PRICE_HIKE = "price_hike"
    TRIAL_EXPIRING = "trial_expiring"
    KILL_SWITCH = "kill_switch"
    DISPUTE_READY = "dispute_ready"
    GENERAL = "general"


# ---------------------------------------------------------------------------
# Core domain models
# ---------------------------------------------------------------------------

class Transaction(BaseModel):
    id: str
    user_id: str
    merchant_raw: str                          # Raw string from Plaid, e.g. "BODi*ONLINE"
    merchant_name: str | None = None           # Decoded name, e.g. "Beachbody"
    amount: Decimal
    currency: str = "USD"
    date: datetime
    account_id: str
    plaid_transaction_id: str
    is_recurring: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class EmailEvent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    gmail_message_id: str
    subject: str
    sender: str
    body_text: str
    received_at: datetime
    labels: list[str] = Field(default_factory=list)
    is_receipt: bool = False
    is_subscription_related: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class Subscription(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    merchant_raw: str
    merchant_name: str
    category: SubscriptionCategory = SubscriptionCategory.UNKNOWN
    cancel_url: str | None = None
    amount_baseline: Decimal
    billing_cycle_days: int = 30               # Inferred from transaction history
    next_billing_date: datetime | None = None
    last_billed_date: datetime | None = None
    is_trial: bool = False
    trial_end_date: datetime | None = None
    kill_switch_status: KillSwitchStatus = KillSwitchStatus.GREEN
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class PriceHike(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    subscription_id: str
    user_id: str
    previous_amount: Decimal
    new_amount: Decimal
    delta: Decimal
    annual_impact: Decimal                     # delta * 12 (or * billing_cycles_per_year)
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    transaction_id: str


class Dispute(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    subscription_id: str
    transaction_id: str
    status: DisputeStatus = DisputeStatus.INITIATED
    draft_email_subject: str | None = None
    draft_email_body: str | None = None
    tos_excerpt: str | None = None
    evidence_summary: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class UserNotificationPreferences(BaseModel):
    user_id: str
    channels: list[NotificationChannel] = Field(
        default_factory=lambda: [NotificationChannel.IN_APP]
    )
    quiet_hours_start: int | None = None       # Hour in 24h format, e.g. 22
    quiet_hours_end: int | None = None         # Hour in 24h format, e.g. 8
    email_address: str | None = None
    fcm_token: str | None = None


class Alert(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    alert_type: AlertType
    title: str
    body: str
    payload: dict[str, Any] = Field(default_factory=dict)
    channels: list[NotificationChannel] = Field(default_factory=list)
    dispatched_at: datetime | None = None
    read_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
