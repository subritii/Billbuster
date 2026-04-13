"""
Terms of Service scraper.
Uses Playwright (headless Chromium) + BeautifulSoup to extract
the refund/cancellation policy section from a vendor's ToS page.
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Common page paths to try for ToS / refund policies
TOS_PATHS = [
    "/terms", "/terms-of-service", "/tos", "/legal/terms",
    "/refund-policy", "/cancellation-policy", "/legal/refunds",
    "/help/refunds", "/support/refunds",
]

REFUND_KEYWORDS = [
    "refund", "cancellation", "cancel", "money back", "chargeback",
    "dispute", "billing", "subscription", "trial",
]

MAX_CONTENT_LENGTH = 8000  # chars to return (token budget)


async def scrape_tos(url: str) -> str | None:
    """
    Scrape the ToS / refund policy page for a given vendor URL.
    Returns a cleaned text excerpt focused on refund/cancellation terms.
    Returns None if scraping fails.
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.warning("Playwright not installed — skipping ToS scrape")
        return None

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = await context.new_page()

        # Extract base URL
        from urllib.parse import urlparse
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"

        content = None
        pages_to_try = [url] + [base_url + path for path in TOS_PATHS]

        for target_url in pages_to_try:
            try:
                response = await page.goto(target_url, timeout=15000, wait_until="domcontentloaded")
                if response and response.status == 200:
                    html = await page.content()
                    content = _extract_refund_section(html)
                    if content:
                        logger.info("Scraped ToS from %s", target_url)
                        break
            except Exception as exc:
                logger.debug("Failed to load %s: %s", target_url, exc)
                continue

        await browser.close()
        return content


def _extract_refund_section(html: str) -> str | None:
    """
    Parse HTML and extract paragraphs/sections mentioning refund/cancellation terms.
    """
    soup = BeautifulSoup(html, "html.parser")

    # Remove boilerplate elements
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    # Try to find a section specifically about refunds/cancellations
    headings = soup.find_all(re.compile(r"^h[1-6]$"))
    refund_section_text: list[str] = []

    for heading in headings:
        heading_text = heading.get_text(strip=True).lower()
        if any(kw in heading_text for kw in ["refund", "cancel", "billing", "payment"]):
            # Collect sibling paragraphs until the next heading
            content_parts = []
            for sibling in heading.next_siblings:
                if sibling.name and re.match(r"^h[1-6]$", sibling.name):
                    break
                if hasattr(sibling, "get_text"):
                    text = sibling.get_text(strip=True, separator=" ")
                    if text:
                        content_parts.append(text)
            if content_parts:
                refund_section_text.append(f"## {heading.get_text(strip=True)}\n" + "\n".join(content_parts))

    if refund_section_text:
        return "\n\n".join(refund_section_text)[:MAX_CONTENT_LENGTH]

    # Fallback: search all paragraphs for refund keywords
    paragraphs = soup.find_all("p")
    relevant: list[str] = []
    for p in paragraphs:
        text = p.get_text(strip=True, separator=" ")
        if any(kw in text.lower() for kw in REFUND_KEYWORDS):
            relevant.append(text)

    if relevant:
        return "\n\n".join(relevant)[:MAX_CONTENT_LENGTH]

    return None
