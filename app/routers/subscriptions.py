"""
Subscription routes:
  GET /subscriptions        — list all subscriptions
  GET /subscriptions/:id    — single subscription details
  GET /dashboard/horizon    — 7-day billing timeline
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.middleware.auth import get_current_user
from db.schema import SubscriptionModel, UserModel
from db.session import get_db_session

router = APIRouter(tags=["subscriptions"])


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class SubscriptionResponse(BaseModel):
    id: str
    merchant_name: str
    merchant_raw: str
    category: str
    cancel_url: str | None
    amount_baseline: str
    billing_cycle_days: int
    next_billing_date: str | None
    last_billed_date: str | None
    is_trial: bool
    trial_end_date: str | None
    kill_switch_status: str


class HorizonItem(BaseModel):
    subscription_id: str
    merchant_name: str
    amount: str
    next_billing_date: str
    days_until_billing: int
    kill_switch_status: str
    progress_pct: float  # 0–100, showing how close we are to billing


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/subscriptions", response_model=list[SubscriptionResponse])
async def list_subscriptions(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    result = await db.execute(
        select(SubscriptionModel).where(SubscriptionModel.user_id == current_user.id)
    )
    subs = result.scalars().all()
    return [_to_response(s) for s in subs]


@router.get("/subscriptions/{subscription_id}", response_model=SubscriptionResponse)
async def get_subscription(
    subscription_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    result = await db.execute(
        select(SubscriptionModel).where(
            SubscriptionModel.id == subscription_id,
            SubscriptionModel.user_id == current_user.id,
        )
    )
    sub = result.scalar_one_or_none()
    if sub is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return _to_response(sub)


@router.get("/dashboard/horizon", response_model=list[HorizonItem])
async def get_horizon(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Return trial subscriptions converting to paid within the next 7 days."""
    now = datetime.now(timezone.utc)
    horizon = now + timedelta(days=7)

    result = await db.execute(
        select(SubscriptionModel).where(
            SubscriptionModel.user_id == current_user.id,
            SubscriptionModel.is_trial == True,
            SubscriptionModel.next_billing_date.isnot(None),
            SubscriptionModel.next_billing_date <= horizon,
        )
    )
    subs = result.scalars().all()

    items: list[HorizonItem] = []
    for sub in sorted(subs, key=lambda s: s.next_billing_date or now):
        billing_dt = sub.next_billing_date
        if billing_dt.tzinfo is None:
            billing_dt = billing_dt.replace(tzinfo=timezone.utc)
        days_remaining = max(0, (billing_dt - now).days)
        cycle = sub.billing_cycle_days or 30
        # Progress: 0% = just billed, 100% = billing today
        progress_pct = round(max(0.0, min(100.0, (1 - days_remaining / cycle) * 100)), 1)

        items.append(
            HorizonItem(
                subscription_id=sub.id,
                merchant_name=sub.merchant_name,
                amount=str(sub.amount_baseline),
                next_billing_date=billing_dt.isoformat(),
                days_until_billing=days_remaining,
                kill_switch_status=sub.kill_switch_status,
                progress_pct=progress_pct,
            )
        )
    return items


def _to_response(sub: SubscriptionModel) -> SubscriptionResponse:
    return SubscriptionResponse(
        id=sub.id,
        merchant_name=sub.merchant_name,
        merchant_raw=sub.merchant_raw,
        category=sub.category,
        cancel_url=sub.cancel_url,
        amount_baseline=str(sub.amount_baseline),
        billing_cycle_days=sub.billing_cycle_days,
        next_billing_date=sub.next_billing_date.isoformat() if sub.next_billing_date else None,
        last_billed_date=sub.last_billed_date.isoformat() if sub.last_billed_date else None,
        is_trial=sub.is_trial,
        trial_end_date=sub.trial_end_date.isoformat() if sub.trial_end_date else None,
        kill_switch_status=sub.kill_switch_status,
    )

@router.post("/subscriptions/{subscription_id}/cancel")
async def cancel_subscription(
    subscription_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """
    Trigger the One-Tap Cancel portal.
    In a real app, this would spawn a Playwright background task to cancel the account.
    We will mock the completion after a short delay for demonstration.
    """
    import asyncio
    
    result = await db.execute(
        select(SubscriptionModel).where(
            SubscriptionModel.id == subscription_id,
            SubscriptionModel.user_id == current_user.id,
        )
    )
    sub = result.scalar_one_or_none()
    if sub is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
        
    # Simulate Playwright headless bot execution time
    # In reality, this would emit an event or celery task
    await asyncio.sleep(2)
    
    # Update status to assume success for the UI demo
    sub.kill_switch_status = "red" # Indicates cancelled or terminated actively
    await db.commit()
    
    return {"status": "success", "message": f"Successfully automated cancellation for {sub.merchant_name}"}
