"""
Gmail API client — fetches subscription-related emails and receipts.
"""
from __future__ import annotations

import base64
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from shared.models import EmailEvent

logger = logging.getLogger(__name__)

SUBSCRIPTION_KEYWORDS = [
    "subscription", "receipt", "invoice", "billing", "payment", "renewal",
    "auto-renew", "charge", "trial", "plan", "membership",
]

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def _build_gmail_service(credentials_json: str):
    """Build an authenticated Gmail service from stored credentials JSON."""
    creds_data = json.loads(credentials_json)
    creds = Credentials(
        token=creds_data.get("token"),
        refresh_token=creds_data.get("refresh_token"),
        token_uri=creds_data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=creds_data.get("client_id"),
        client_secret=creds_data.get("client_secret"),
        scopes=creds_data.get("scopes", SCOPES),
    )
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _decode_body(payload: dict) -> str:
    """Recursively decode email body from Gmail API payload."""
    if "body" in payload and payload["body"].get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="ignore")
    if "parts" in payload:
        for part in payload["parts"]:
            text = _decode_body(part)
            if text:
                return text
    return ""


def _is_subscription_related(subject: str, body: str) -> bool:
    text = (subject + " " + body).lower()
    return any(kw in text for kw in SUBSCRIPTION_KEYWORDS)


def fetch_subscription_emails(
    credentials_json: str,
    user_id: str,
    max_results: int = 100,
    query: str = "newer_than:90d",
) -> list[EmailEvent]:
    """
    Fetch recent emails and filter for subscription/receipt-related ones.
    Returns normalised EmailEvent objects.
    """
    service = _build_gmail_service(credentials_json)
    subscription_query = (
        f"({query}) ({' OR '.join(SUBSCRIPTION_KEYWORDS[:6])})"
    )

    results = (
        service.users()
        .messages()
        .list(userId="me", q=subscription_query, maxResults=max_results)
        .execute()
    )

    messages = results.get("messages", [])
    email_events: list[EmailEvent] = []

    for msg_ref in messages:
        try:
            msg = (
                service.users()
                .messages()
                .get(userId="me", id=msg_ref["id"], format="full")
                .execute()
            )
            headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
            subject = headers.get("Subject", "")
            sender = headers.get("From", "")
            date_str = headers.get("Date", "")
            labels = msg.get("labelIds", [])
            body = _decode_body(msg["payload"])

            try:
                received_at = datetime.strptime(
                    date_str[:31].strip(), "%a, %d %b %Y %H:%M:%S %z"
                )
            except (ValueError, IndexError):
                received_at = datetime.now(timezone.utc)

            is_receipt = any(
                kw in subject.lower() for kw in ["receipt", "invoice", "order confirmation"]
            )

            email_events.append(
                EmailEvent(
                    id=str(uuid4()),
                    user_id=user_id,
                    gmail_message_id=msg_ref["id"],
                    subject=subject,
                    sender=sender,
                    body_text=body[:5000],  # Cap to 5k chars
                    received_at=received_at,
                    labels=labels,
                    is_receipt=is_receipt,
                    is_subscription_related=_is_subscription_related(subject, body),
                )
            )
        except Exception as exc:
            logger.warning("Failed to process email %s: %s", msg_ref["id"], exc)
            continue

    logger.info("Fetched %d subscription emails for user %s", len(email_events), user_id)
    return email_events
