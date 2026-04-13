"""
Event router — reads from the Redis Streams event bus and dispatches
each event through the LangGraph graph.
"""
from __future__ import annotations

import asyncio
import logging

from shared.bus import get_bus, EventBus
from shared.events import GROUP_ORCHESTRATOR, deserialize_event
from orchestrator.graph import compiled_graph, OrchestratorState

logger = logging.getLogger(__name__)

ALERT_EVENT_TYPES = {
    "PRICE_HIKE_DETECTED",
    "TRIAL_EXPIRING",
    "KILL_SWITCH_STATUS_UPDATE",
    "DISPUTE_DRAFT_READY",
}


async def run_router(redis_url: str | None = None) -> None:
    """
    Infinite loop: read events from the bus and invoke the LangGraph graph.
    Designed to run as a long-lived async task.
    """
    bus = get_bus(redis_url)
    await bus.connect()
    logger.info("Orchestrator router started, listening on event bus…")

    async for entry_id, event in bus.consume(
        group=GROUP_ORCHESTRATOR,
        consumer_name="orchestrator_main",
    ):
        logger.info("Received event: %s (user=%s)", event.event_type, event.user_id)

        initial_state: OrchestratorState = {
            "user_id": event.user_id,
            "event_type": event.event_type,
            "event_payload": event.payload,
            "emitted_events": [],
            "errors": [],
        }

        try:
            result = await compiled_graph.ainvoke(initial_state)
            if result["errors"]:
                logger.warning(
                    "Graph completed with errors for event %s: %s",
                    event.event_type,
                    result["errors"],
                )
            else:
                logger.info(
                    "Graph completed for event %s, nodes run: %s",
                    event.event_type,
                    [e["node"] for e in result.get("emitted_events", [])],
                )
        except Exception as exc:
            logger.exception("Unhandled error processing event %s: %s", event.event_type, exc)

        # Acknowledge message regardless — prevent infinite redelivery
        await bus.ack(GROUP_ORCHESTRATOR, entry_id)
