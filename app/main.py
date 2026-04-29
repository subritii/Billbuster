"""
FastAPI application entry point.
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import alerts, auth, disputes, ingestion, subscriptions
from shared.bus import get_bus
from shared.config import get_settings

structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.stdlib.LoggerFactory(),
)

logging.basicConfig(level=logging.INFO)
logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    settings = get_settings()

    # Connect to Redis event bus
    bus = get_bus(settings.redis_url)
    await bus.connect()
    logger.info("Redis event bus connected")

    # Start orchestrator router in the background
    from orchestrator.router import run_router
    router_task = asyncio.create_task(run_router(settings.redis_url))
    logger.info("Orchestrator router started")

    # Create tables
    from db.schema import Base
    from db.session import get_engine
    engine = get_engine()
    async with engine.begin() as conn:
        from db.schema import UserModel, SubscriptionModel, TransactionModel, DisputeModel
        await conn.run_sync(Base.metadata.create_all)
    logger.info("DB tables verified")

    yield

    # Shutdown
    router_task.cancel()
    await bus.close()
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="BillBuster API",
        description="Multi-agent AI system to monitor, decode, and fight back against the subscription economy",
        version="0.1.0",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://localhost:3001"],  # Next.js dev server
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(ingestion.router)
    app.include_router(subscriptions.router)
    app.include_router(disputes.router)
    app.include_router(alerts.router)

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()
