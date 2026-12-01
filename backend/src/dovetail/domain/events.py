"""Run_Events: the single event shape the backend emits (R16.2)."""
from datetime import UTC, datetime
from typing import Literal
from pydantic import BaseModel

EventType = Literal[
    "run_started", "node_state", "health", "active_revision_changed",
    "transplant_step", "reconstruction_step", "run_completed", "injection",
    "demo_step", "demo_check_failed",
]


class RunEvent(BaseModel):
    event_type: EventType
    revision_id: str
    run_id: str | None
    node_ids: list[str]
    timestamp: str  # ISO-8601
    payload: dict


def make_event(event_type: EventType, revision_id: str, run_id: str | None,
               node_ids: list[str], payload: dict) -> RunEvent:
    return RunEvent(event_type=event_type, revision_id=revision_id, run_id=run_id,
                    node_ids=node_ids, timestamp=datetime.now(UTC).isoformat(), payload=payload)
