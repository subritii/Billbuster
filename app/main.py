"""
FastAPI application entry point.
"""
from __future__ import annotations

import asyncio
import logging
import re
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
        from sqlalchemy import text
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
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

    configured_origins = settings.parsed_allowed_origins
    explicit_origins = [origin for origin in configured_origins if "*" not in origin]
    wildcard_origins = [origin for origin in configured_origins if "*" in origin]
    allow_origin_regex = None

    if wildcard_origins:
        regex_patterns = []
        for origin in wildcard_origins:
            escaped_origin = re.escape(origin).replace(r"\*", ".*")
            regex_patterns.append(f"^{escaped_origin}$")
        allow_origin_regex = "|".join(regex_patterns)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=explicit_origins,
        allow_origin_regex=allow_origin_regex,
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
