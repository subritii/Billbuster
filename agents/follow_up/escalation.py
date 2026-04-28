"""
Prompts and logic for evaluating merchant replies to dispute emails.
"""

from __future__ import annotations

import json
from shared.config import get_settings

ESCALATION_SYSTEM = """
You are BillBuster's Chargeback Escalation engine.
Your job is to read an email thread regarding a refund/cancellation request.
Analyze the latest reply from the merchant.
Return a structured JSON output with:
```json
{
  "escalation_decision": "chargeback_ready" | "pending" | "resolved",
  "reasoning": "A short summary of why."
}
```
Use "chargeback_ready" if they refuse to refund or are unhelpful.
Use "pending" if they asked for more information.
Use "resolved" if they confirmed the refund and cancellation.
"""

ESCALATION_USER = """
Original Dispute Request:
{original_draft}

Merchant Reply:
{merchant_reply}
"""
