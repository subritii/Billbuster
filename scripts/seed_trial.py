"""
Seed a test trial subscription for development.

Usage:
  python scripts/seed_trial.py --email you@example.com
  python scripts/seed_trial.py --email you@example.com --days 3 --merchant "OpenAI Pro" --amount 29.99
  python scripts/seed_trial.py --email you@example.com --hours 12   # triggers guardian alert (<24h)
  python scripts/seed_trial.py --email you@example.com --list       # show existing trial subs
  python scripts/seed_trial.py --email you@example.com --delete <id>

Options:
  --email      User email (required)
  --days       Days until trial converts to paid  [default: 5]
  --hours      Override --days with an hours value (e.g. 12 puts it <24h, triggering the guardian alert)
  --merchant   Merchant name                      [default: "Acme Pro"]
  --amount     Post-trial monthly amount          [default: 14.99]
  --list       List existing trial subscriptions for this user
  --delete     Delete a trial subscription by ID
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

sys.path.insert(0, ".")  # run from repo root

from sqlalchemy import select, delete as sa_delete

from db.session import get_engine
from db.schema import SubscriptionModel, UserModel
from sqlalchemy.ext.asyncio import AsyncSession


async def get_user(session: AsyncSession, email: str) -> UserModel:
    result = await session.execute(select(UserModel).where(UserModel.email == email))
    user = result.scalar_one_or_none()
    if user is None:
        print(f"No user found with email '{email}'. Register first via POST /auth/register.")
        sys.exit(1)
    return user


async def seed(email: str, days: float, merchant: str, amount: float) -> None:
    now = datetime.now(timezone.utc)
    trial_end = now + timedelta(days=days)

    engine = get_engine()
    async with AsyncSession(engine) as session:
        user = await get_user(session, email)

        sub = SubscriptionModel(
            id=str(uuid4()),
            user_id=user.id,
            merchant_raw=merchant.upper().replace(" ", "_"),
            merchant_name=merchant,
            category="productivity",
            cancel_url=f"https://example.com/cancel",
            amount_baseline=Decimal(str(amount)),   # post-trial charge (is_trial badge shows it's free now)
            billing_cycle_days=30,
            next_billing_date=trial_end,            # when first paid charge hits
            last_billed_date=None,
            is_trial=True,
            trial_end_date=trial_end,
            kill_switch_status="green",
        )
        session.add(sub)
        await session.commit()
        await session.refresh(sub)

    hours_left = days * 24
    print(f"Created trial subscription:")
    print(f"  ID:          {sub.id}")
    print(f"  Merchant:    {merchant}")
    print(f"  Trial ends:  {trial_end.strftime('%Y-%m-%d %H:%M UTC')}  ({hours_left:.0f}h from now)")
    print(f"  Post-trial:  ${amount:.2f}/mo")
    print()
    if hours_left <= 24:
        print("Guardian alert will fire on next scan (trial_end_date < 24h).")
    else:
        print(f"Dashboard horizon will show this (next_billing_date within 7 days: {days <= 7}).")
    print(f"  → Restart the API or call GET /subscriptions to see it.")


async def list_trials(email: str) -> None:
    engine = get_engine()
    async with AsyncSession(engine) as session:
        user = await get_user(session, email)
        result = await session.execute(
            select(SubscriptionModel).where(
                SubscriptionModel.user_id == user.id,
                SubscriptionModel.is_trial == True,
            )
        )
        subs = result.scalars().all()

    if not subs:
        print("No trial subscriptions found.")
        return

    now = datetime.now(timezone.utc)
    print(f"{'ID':<38}  {'Merchant':<20}  {'Trial ends':<22}  Hours left")
    print("-" * 95)
    for s in subs:
        end = s.trial_end_date
        if end and end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        hours = (end - now).total_seconds() / 3600 if end else 0
        print(f"{s.id:<38}  {s.merchant_name:<20}  {str(end)[:19]:<22}  {hours:.1f}h")


async def delete_trial(email: str, sub_id: str) -> None:
    engine = get_engine()
    async with AsyncSession(engine) as session:
        user = await get_user(session, email)
        result = await session.execute(
            select(SubscriptionModel).where(
                SubscriptionModel.id == sub_id,
                SubscriptionModel.user_id == user.id,
            )
        )
        sub = result.scalar_one_or_none()
        if sub is None:
            print(f"Subscription {sub_id} not found for this user.")
            sys.exit(1)
        await session.delete(sub)
        await session.commit()
    print(f"Deleted {sub_id}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed a trial subscription for testing.")
    parser.add_argument("--email",    required=True,  help="User email")
    parser.add_argument("--days",     type=float, default=5.0, help="Days until trial ends (default 5)")
    parser.add_argument("--hours",    type=float, default=None, help="Hours until trial ends (overrides --days)")
    parser.add_argument("--merchant", default="Acme Pro", help="Merchant name (default 'Acme Pro')")
    parser.add_argument("--amount",   type=float, default=14.99, help="Post-trial price (default 14.99)")
    parser.add_argument("--list",     action="store_true", help="List existing trial subscriptions")
    parser.add_argument("--delete",   metavar="ID", help="Delete a trial subscription by ID")
    args = parser.parse_args()

    if args.list:
        asyncio.run(list_trials(args.email))
    elif args.delete:
        asyncio.run(delete_trial(args.email, args.delete))
    else:
        days = args.days if args.hours is None else args.hours / 24
        asyncio.run(seed(args.email, days, args.merchant, args.amount))


if __name__ == "__main__":
    main()
