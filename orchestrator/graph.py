"""
LangGraph state graph definition for the BillBuster orchestrator.

The graph encodes the event-driven routing logic:
  TRANSACTIONS_INGESTED  →  Ghost Plan Detector + Guardian Agent
  SUBSCRIPTION_CLASSIFIED → Guardian Agent
  PRICE_HIKE_DETECTED    → Notification Agent
  TRIAL_EXPIRING         → Notification Agent
  KILL_SWITCH_STATUS_UPDATE → Notification Agent
  DISPUTE_INITIATED      → Refund Recoup Agent
  DISPUTE_DRAFT_READY    → Notification Agentok
  CHECK_FOLLOW_UPS       → Follow Up Agent
"""
from __future__ import annotations

from typing import Annotated, TypedDict

from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages


# ---------------------------------------------------------------------------
# State definition
# ---------------------------------------------------------------------------

class OrchestratorState(TypedDict):
    """State passed between nodes in the LangGraph graph."""
    user_id: str
    event_type: str
    event_payload: dict
    # Accumulated list of sub-events emitted during this run
    emitted_events: list[dict]
    # Error accumulator
    errors: list[str]


# ---------------------------------------------------------------------------
# Node functions (thin wrappers — real logic is in agent classes)
# ---------------------------------------------------------------------------

async def node_ghost_detector(state: OrchestratorState) -> OrchestratorState:
    """Run the Ghost Plan Detector for newly ingested transactions."""
    from db.session import get_session_factory
    from shared.bus import get_bus
    from agents.ghost_detector.agent import GhostPlanDetector

    transaction_ids = state["event_payload"].get("transaction_ids", [])
    email_event_ids = state["event_payload"].get("email_event_ids", [])
    if not transaction_ids and not email_event_ids:
        return state

    async with get_session_factory()() as db:
        agent = GhostPlanDetector(db=db, bus=get_bus())
        await get_bus().connect()
        try:
            await agent.run(
                user_id=state["user_id"],
                transaction_ids=transaction_ids,
                email_event_ids=email_event_ids,
            )
            state["emitted_events"].append({"node": "ghost_detector", "status": "ok"})
        except Exception as exc:
            state["errors"].append(f"ghost_detector: {exc}")

    return state


async def node_guardian(state: OrchestratorState) -> OrchestratorState:
    """Run the Guardian Agent to check for price hikes + kill switch updates."""
    from db.session import get_session_factory
    from shared.bus import get_bus
    from agents.guardian.agent import GuardianAgent

    subscription_id = state["event_payload"].get("subscription_id")

    async with get_session_factory()() as db:
        agent = GuardianAgent(db=db, bus=get_bus())
        try:
            await agent.run(
                user_id=state["user_id"],
                subscription_id=subscription_id,
            )
            state["emitted_events"].append({"node": "guardian", "status": "ok"})
        except Exception as exc:
            state["errors"].append(f"guardian: {exc}")

    return state


async def node_refund_recoup(state: OrchestratorState) -> OrchestratorState:
    """Run the Refund Recoup Agent to draft a dispute email."""
    from db.session import get_session_factory
    from shared.bus import get_bus
    from agents.refund_recoup.agent import RefundRecoupAgent

    dispute_id = state["event_payload"].get("dispute_id")
    additional_context = state["event_payload"].get("additional_context", "")
    if not dispute_id:
        state["errors"].append("refund_recoup: missing dispute_id in payload")
        return state

    async with get_session_factory()() as db:
        agent = RefundRecoupAgent(db=db, bus=get_bus())
        try:
            await agent.run(
                user_id=state["user_id"],
                dispute_id=dispute_id,
                additional_context=additional_context,
            )
            state["emitted_events"].append({"node": "refund_recoup", "status": "ok"})
        except Exception as exc:
            state["errors"].append(f"refund_recoup: {exc}")

    return state


async def node_notification(state: OrchestratorState) -> OrchestratorState:
    """Run the Notification Agent to dispatch the alert."""
    from db.session import get_session_factory
    from shared.bus import get_bus
    from shared.events import BaseEvent
    from agents.notification.agent import NotificationAgent

    # Reconstruct a minimal event for the notification agent
    event = BaseEvent(
        event_type=state["event_type"],
        user_id=state["user_id"],
        payload=state["event_payload"],
    )

    async with get_session_factory()() as db:
        agent = NotificationAgent(db=db, bus=get_bus())
        try:
            await agent.handle_event(event)
            state["emitted_events"].append({"node": "notification", "status": "ok"})
        except Exception as exc:
            state["errors"].append(f"notification: {exc}")

    return state


async def node_follow_up(state: OrchestratorState) -> OrchestratorState:
    """Run the Follow Up agent to monitor replies and escalate chargebacks."""
    from db.session import get_session_factory
    from shared.bus import get_bus
    from agents.follow_up.agent import FollowUpAgent

    async with get_session_factory()() as db:
        agent = FollowUpAgent(db=db, bus=get_bus())
        try:
            await agent.run(user_id=state["user_id"])
            state["emitted_events"].append({"node": "follow_up", "status": "ok"})
        except Exception as exc:
            state["errors"].append(f"follow_up: {exc}")

    return state


# ---------------------------------------------------------------------------
# Routing logic
# ---------------------------------------------------------------------------

def route_event(state: OrchestratorState) -> str:
    """Route to the correct node(s) based on the incoming event type."""
    event_type = state["event_type"]
    routing = {
        "TRANSACTIONS_INGESTED": "ghost_detector",
        "SUBSCRIPTION_CLASSIFIED": "guardian",
        "PRICE_HIKE_DETECTED": "notification",
        "TRIAL_EXPIRING": "notification",
        "KILL_SWITCH_STATUS_UPDATE": "notification",
        "DISPUTE_INITIATED": "refund_recoup",
        "DISPUTE_DRAFT_READY": "notification",
        "CHECK_FOLLOW_UPS": "follow_up",
    }
    return routing.get(event_type, END)


def route_after_ghost_detector(state: OrchestratorState) -> str:
    """After ghost detection, run the guardian on each classified subscription."""
    # The ghost detector may have emitted SUBSCRIPTION_CLASSIFIED events,
    # but we also want to run the guardian as part of the same pipeline.
    return "guardian"


# ---------------------------------------------------------------------------
# Build the graph
# ---------------------------------------------------------------------------

def build_graph() -> StateGraph:
    graph = StateGraph(OrchestratorState)

    # Add nodes
    graph.add_node("ghost_detector", node_ghost_detector)
    graph.add_node("guardian", node_guardian)
    graph.add_node("refund_recoup", node_refund_recoup)
    graph.add_node("notification", node_notification)
    graph.add_node("follow_up", node_follow_up)

    # Entry point: route based on event type
    graph.set_conditional_entry_point(
        route_event,
        {
            "ghost_detector": "ghost_detector",
            "guardian": "guardian",
            "notification": "notification",
            "refund_recoup": "refund_recoup",
            "follow_up": "follow_up",
            END: END,
        },
    )

    # After ghost_detector → run guardian
    graph.add_conditional_edges(
        "ghost_detector",
        route_after_ghost_detector,
        {"guardian": "guardian"},
    )

    # Terminal nodes go to END
    graph.add_edge("guardian", END)
    graph.add_edge("refund_recoup", END)
    graph.add_edge("notification", END)
    graph.add_edge("follow_up", END)

    return graph


# Compiled graph — import and invoke from run.py
compiled_graph = build_graph().compile()
