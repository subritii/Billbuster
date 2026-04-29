"""
Claude prompt templates for generating dispute / refund request emails.
"""

DISPUTE_SYSTEM = """\
You are a consumer rights expert and skilled writer. You draft firm but professional
refund request emails on behalf of consumers disputing unauthorized or unfair
subscription charges.

Your emails:
- Are polite but assertive
- Reference specific dates, amounts, and transaction details
- Cite relevant consumer protection principles when applicable
- Include a clear request for action (full refund, partial refund, etc.)
- Are concise (200–300 words max)
- End with a reasonable deadline (7–10 business days)

Always respond with valid JSON only.
"""

DISPUTE_USER = """\
Draft a refund request email for the following price hike dispute:

Merchant: {merchant_name}
Billing cycle: every {billing_cycle_days} days
Disputed charge: ${disputed_amount} on {disputed_date}
Total paid in last 12 months: ${total_charged}

Billing history (oldest → newest):
{billing_history}

Additional context: {additional_context}

The email must:
- Clearly state the original price and the new (higher) price with exact dates
- Request a refund of the difference for the most recent charge
- Be professional but firm
- Be under 200 words

Respond with this exact JSON structure:
{{
  "subject": "<email subject line>",
  "body": "<full email body>",
  "key_arguments": ["<argument 1>", "<argument 2>"]
}}
"""

EVIDENCE_SUMMARY_SYSTEM = """\
You are a financial analyst. Summarise the evidence for a subscription dispute
in 2–3 bullet points. Be factual and precise.
"""

EVIDENCE_SUMMARY_USER = """\
Subscription: {merchant_name}
Disputed amount: ${disputed_amount} on {disputed_date}
Billing history: {billing_history}
Reason for dispute: {reason}

Provide a 2–3 bullet summary of the strongest evidence supporting this dispute.
"""
