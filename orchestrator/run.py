"""
Entry point for the orchestrator.

Usage:
  python -m orchestrator.run                          # Start event router
  python -m orchestrator.run --user-id test_user_123  # Manual ingestion run
"""
from __future__ import annotations

import argparse
import asyncio
import logging

import structlog

structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.stdlib.LoggerFactory(),
)

logging.basicConfig(level=logging.INFO)
logger = structlog.get_logger(__name__)


async def run_manual_ingestion(user_id: str) -> None:
    """Trigger a manual ingestion run for a specific user."""
    from db.session import get_session_factory
    from shared.bus import get_bus
    from shared.config import get_settings
    from agents.ingestion.agent import IngestionAgent

    settings = get_settings()
    bus = get_bus(settings.redis_url)
    await bus.connect()

    async with get_session_factory()() as db:
        from sqlalchemy import select
        from db.schema import UserModel

        result = await db.execute(select(UserModel).where(UserModel.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            logger.error("User not found", user_id=user_id)
            return
        if not user.plaid_access_token:
            logger.error("User has no Plaid access token", user_id=user_id)
            return
        if not user.gmail_credentials_json:
            logger.error("User has no Gmail credentials", user_id=user_id)
            return

        agent = IngestionAgent(db=db, bus=bus)
        await agent.run(
            user_id=user_id,
            plaid_access_token=user.plaid_access_token,
            gmail_credentials_json=user.gmail_credentials_json,
        )

    logger.info("Manual ingestion complete", user_id=user_id)


async def main() -> None:
    parser = argparse.ArgumentParser(description="BillBuster Orchestrator")
    parser.add_argument(
        "--user-id",
        type=str,
        help="Run a manual ingestion for a specific user ID instead of starting the router",
    )
    args = parser.parse_args()

    if args.user_id:
        await run_manual_ingestion(args.user_id)
    else:
        from orchestrator.router import run_router
        await run_router()


if __name__ == "__main__":
    asyncio.run(main())
