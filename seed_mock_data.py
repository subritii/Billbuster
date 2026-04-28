import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from db.schema import UserModel, SubscriptionModel, AlertModel, DisputeModel

async def seed():
    engine = create_async_engine("postgresql+asyncpg://admin:secret@localhost:5432/subscriptions")
    SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    
    async with SessionLocal() as db:
        # Create a mock user
        user = UserModel(
            id="mock-user-123",
            email="test@example.com",
            hashed_password="mock",
        )
        db.add(user)
        try:
            await db.commit()
        except:
            await db.rollback() # User might already exist
            
        now = datetime.now(timezone.utc)
            
        # Seed Subscriptions
        subs = [
            SubscriptionModel(
                id="sub-1",
                user_id="mock-user-123",
                merchant_raw="NETFLIX.COM",
                merchant_name="Netflix",
                category="streaming / entertainment",
                amount_baseline=Decimal("22.99"),
                billing_cycle_days=30,
                next_billing_date=now + timedelta(days=4),
                kill_switch_status="green"
            ),
            SubscriptionModel(
                id="sub-2",
                user_id="mock-user-123",
                merchant_raw="ADOBE *CREATIVE CLOUD",
                merchant_name="Adobe Creative Cloud",
                category="software / saas",
                amount_baseline=Decimal("54.99"),
                billing_cycle_days=30,
                next_billing_date=now + timedelta(days=1),
                kill_switch_status="yellow"
            ),
            SubscriptionModel(
                id="sub-3",
                user_id="mock-user-123",
                merchant_raw="GYM*PLANET FITNESS",
                merchant_name="Planet Fitness",
                category="health / fitness",
                amount_baseline=Decimal("10.00"),
                billing_cycle_days=30,
                next_billing_date=now + timedelta(days=22),
                kill_switch_status="red"
            )
        ]
        
        for sub in subs:
            db.add(sub)
            
        try:
            await db.commit()
            print("Successfully injected mock subscriptions!")
        except Exception as e:
            print("Already seeded or error:", e)

if __name__ == "__main__":
    asyncio.run(seed())
