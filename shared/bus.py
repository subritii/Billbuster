
"""
Redis Streams client — thin async wrapper used by all agents to publish
and consume events without coupling them to the underlying transport.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator

import redis.asyncio as aioredis

from shared.events import (
    STREAM_MAIN,
    STREAM_ALERTS,
    GROUP_ORCHESTRATOR,
    GROUP_NOTIFICATION,
    BaseEvent,
    deserialize_event,
)

logger = logging.getLogger(__name__)


class EventBus:
    """
    Async Redis Streams event bus.

    Usage:
        bus = EventBus(redis_url="redis://localhost:6379/0")
        await bus.connect()
        await bus.publish(my_event)
        async for event in bus.consume(GROUP_ORCHESTRATOR, "ingestion_agent"):
            ...
        await bus.close()
    """

    def __init__(self, redis_url: str, stream: str = STREAM_MAIN) -> None:
        self._redis_url = redis_url
        self._stream = stream
        self._client: aioredis.Redis | None = None

    async def connect(self) -> None:
        self._client = await aioredis.from_url(
            self._redis_url, decode_responses=False, max_connections=20
        )
        await self._ensure_groups()

    async def _ensure_groups(self) -> None:
        """Create consumer groups if they don't exist yet."""
        for group in [GROUP_ORCHESTRATOR, GROUP_NOTIFICATION]:
            try:
                await self._client.xgroup_create(  # type: ignore[union-attr]
                    self._stream, group, id="0", mkstream=True
                )
                logger.info("Created consumer group %s on %s", group, self._stream)
            except aioredis.ResponseError as e:
                if "BUSYGROUP" not in str(e):
                    raise

    async def publish(self, event: BaseEvent, stream: str | None = None) -> str:
        """
        Publish an event to the stream.
        Returns the Redis stream entry ID.
        """
        if self._client is None:
            raise RuntimeError("EventBus not connected. Call await bus.connect() first.")
        target = stream or self._stream
        fields = event.to_redis_fields()
        entry_id = await self._client.xadd(target, fields)  # type: ignore[union-attr]
        logger.debug("Published %s → %s (id=%s)", event.event_type, target, entry_id)
        return entry_id.decode() if isinstance(entry_id, bytes) else entry_id

    async def consume(
        self,
        group: str,
        consumer_name: str,
        stream: str | None = None,
        batch_size: int = 10,
        block_ms: int = 2000,
    ) -> AsyncIterator[tuple[str, BaseEvent]]:
        """
        Async generator that yields (entry_id, event) tuples.
        Uses XREADGROUP so each message is delivered exactly once per group.
        Call ack() when done processing.
        """
        if self._client is None:
            raise RuntimeError("EventBus not connected.")
        target = stream or self._stream
        while True:
            try:
                results = await self._client.xreadgroup(  # type: ignore[union-attr]
                    groupname=group,
                    consumername=consumer_name,
                    streams={target: ">"},
                    count=batch_size,
                    block=block_ms,
                )
                if not results:
                    await asyncio.sleep(0.1)
                    continue
                for _stream, messages in results:
                    for entry_id, fields in messages:
                        try:
                            event = deserialize_event(fields)
                            yield entry_id.decode(), event
                        except Exception as exc:
                            logger.exception("Failed to deserialize event %s: %s", entry_id, exc)
            except aioredis.ConnectionError:
                logger.warning("Redis connection lost, reconnecting in 3s…")
                await asyncio.sleep(3)
                await self.connect()

    async def ack(self, group: str, entry_id: str, stream: str | None = None) -> None:
        """Acknowledge a processed message so it won't be redelivered."""
        if self._client is None:
            raise RuntimeError("EventBus not connected.")
        target = stream or self._stream
        await self._client.xack(target, group, entry_id)  # type: ignore[union-attr]

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None


# ---------------------------------------------------------------------------
# Singleton factory (used by FastAPI lifespan + agents)
# ---------------------------------------------------------------------------

_bus: EventBus | None = None


def get_bus(redis_url: str | None = None) -> EventBus:
    global _bus
    if _bus is None:
        if redis_url is None:
            import os
            redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        _bus = EventBus(redis_url=redis_url)
    return _bus
