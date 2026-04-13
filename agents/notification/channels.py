"""
Notification channel dispatchers: push (FCM), email (Gmail), in-app (DB).
"""
from __future__ import annotations

import json
import logging

from shared.models import Alert

logger = logging.getLogger(__name__)


async def dispatch_push(alert: Alert, fcm_token: str) -> bool:
    """Send a Firebase Cloud Messaging push notification."""
    try:
        import firebase_admin
        from firebase_admin import credentials, messaging

        from shared.config import get_settings
        settings = get_settings()

        # Initialise Firebase app (idempotent)
        if not firebase_admin._apps:
            cred = credentials.Certificate(settings.firebase_credentials_path)
            firebase_admin.initialize_app(cred)

        message = messaging.Message(
            notification=messaging.Notification(title=alert.title, body=alert.body),
            data={k: str(v) for k, v in alert.payload.items()},
            token=fcm_token,
        )
        response = messaging.send(message)
        logger.info("FCM push sent, message_id=%s", response)
        return True
    except Exception as exc:
        logger.warning("FCM push failed for alert %s: %s", alert.id, exc)
        return False


async def dispatch_email(
    alert: Alert,
    recipient_email: str,
    gmail_credentials_json: str,
) -> bool:
    """Send an alert notification via Gmail."""
    try:
        import base64
        from email.mime.text import MIMEText

        import google.auth
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds_data = json.loads(gmail_credentials_json)
        creds = Credentials(
            token=creds_data.get("token"),
            refresh_token=creds_data.get("refresh_token"),
            token_uri=creds_data.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=creds_data.get("client_id"),
            client_secret=creds_data.get("client_secret"),
        )
        service = build("gmail", "v1", credentials=creds, cache_discovery=False)

        message = MIMEText(alert.body)
        message["to"] = recipient_email
        message["subject"] = f"[BillBuster] {alert.title}"
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        service.users().messages().send(userId="me", body={"raw": raw}).execute()
        logger.info("Email notification sent to %s for alert %s", recipient_email, alert.id)
        return True
    except Exception as exc:
        logger.warning("Email notification failed for alert %s: %s", alert.id, exc)
        return False


async def persist_in_app_alert(alert: Alert, db) -> bool:
    """Persist alert to DB for in-app display (dashboard)."""
    try:
        from datetime import datetime, timezone
        from db.schema import AlertModel

        row = AlertModel(
            id=alert.id,
            user_id=alert.user_id,
            alert_type=alert.alert_type.value,
            title=alert.title,
            body=alert.body,
            payload=alert.payload,
            channels=[ch.value for ch in alert.channels],
        )
        db.add(row)
        await db.commit()
        logger.info("In-app alert persisted: %s", alert.id)
        return True
    except Exception as exc:
        logger.warning("In-app alert persistence failed for %s: %s", alert.id, exc)
        return False
