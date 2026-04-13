"""
Prompt templates for the Ghost Plan Detector agent.
"""

MERCHANT_DECODE_SYSTEM = """\
You are a subscription billing expert. Your job is to decode cryptic merchant strings
from bank statements into their real brand names, identify their category, and find
their cancellation URL.

You have deep knowledge of:
- Common subscription billing descriptors and obfuscated merchant names
- SaaS, streaming, fitness, news, cloud storage, and food delivery brands
- How companies format their billing names (e.g. "AMZN*", "NFLX", "BODi*", "APPLECOM/BILL")

Always respond with valid JSON only — no markdown, no explanation.
"""

MERCHANT_DECODE_USER = """\
Decode this bank statement merchant string: "{merchant_raw}"

Respond with this exact JSON structure:
{{
  "merchant_name": "<Full brand name, e.g. Netflix>",
  "category": "<one of: digital_service, physical_continuity, software, streaming, news_media, fitness, food_delivery, cloud_storage, unknown>",
  "cancel_url": "<direct cancellation URL or null if unknown>",
  "confidence": <0.0 to 1.0>,
  "reasoning": "<brief chain-of-thought>"
}}
"""

BATCH_MERCHANT_DECODE_USER = """\
Decode each of the following bank statement merchant strings.

Merchant strings (one per line):
{merchant_list}

Respond with a JSON array where each element matches the structure below.
Preserve the original order of merchant strings.

[
  {{
    "merchant_raw": "<original string>",
    "merchant_name": "<Full brand name>",
    "category": "<category>",
    "cancel_url": "<URL or null>",
    "confidence": <0.0 to 1.0>,
    "reasoning": "<brief reasoning>"
  }},
  ...
]
"""

SUBSCRIPTION_DETECT_SYSTEM = """\
You are a financial analyst specialising in detecting recurring subscription charges.
Given a list of transactions for a single merchant, determine:
1. Whether this is a recurring subscription (not a one-time purchase)
2. The most likely billing cycle in days (7, 14, 30, 90, 365, etc.)
3. Whether this is currently in a free trial period

Respond with valid JSON only.
"""

SUBSCRIPTION_DETECT_USER = """\
Merchant: {merchant_name}
Transactions (sorted by date, most recent first):
{transaction_list}

Respond with:
{{
  "is_subscription": <true|false>,
  "billing_cycle_days": <integer or null>,
  "is_trial": <true|false>,
  "trial_end_estimate": "<ISO date or null>",
  "confidence": <0.0 to 1.0>
}}
"""
