"""
Ingestion routes:
  POST /ingestion/sync  — trigger ingestion for the current user
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.middleware.auth import get_current_user
from db.schema import UserModel
from db.session import get_db_session
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


async def _run_ingestion(user_id: str, plaid_access_token: str, gmail_credentials_json: str) -> None:
    from db.session import get_session_factory
    from shared.bus import get_bus
    from agents.ingestion.agent import IngestionAgent

    try:
        async with get_session_factory()() as db:
            agent = IngestionAgent(db=db, bus=get_bus())
            await agent.run(
                user_id=user_id,
                plaid_access_token=plaid_access_token,
                gmail_credentials_json=gmail_credentials_json,
            )
        logger.info("Ingestion complete for user %s", user_id)
    except Exception as exc:
        logger.exception("Ingestion failed for user %s: %s", user_id, exc)


@router.post("/sync")
async def sync(
    background_tasks: BackgroundTasks,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Trigger ingestion for the current user. Runs in the background."""
    if not current_user.plaid_access_token and not current_user.gmail_credentials_json:
        raise HTTPException(
            status_code=400,
            detail="No accounts connected. Please connect Plaid or Gmail first.",
        )

    if not current_user.plaid_access_token:
        raise HTTPException(status_code=400, detail="No Plaid account connected.")

    background_tasks.add_task(
        _run_ingestion,
        user_id=current_user.id,
        plaid_access_token=current_user.plaid_access_token,
        gmail_credentials_json=current_user.gmail_credentials_json or "{}",
    )

    return {"status": "sync_started", "message": "Ingestion running in background. Check back in a few seconds."}
