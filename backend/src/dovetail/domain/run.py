"""Run value objects: predictions, vital signs, results, revisions, events (R5, R6, R16)."""
from typing import Literal, Protocol

from pydantic import BaseModel

from dovetail.domain.graph import GraphSpec


class GraphRevision(BaseModel):
    revision_id: str
    spec: GraphSpec


class Prediction(BaseModel):
    row_index: int
    predicted_class: str
    confidence: float | None = None  # max class probability, when the source has one


class VitalSigns(BaseModel):
    primary_metric: float | None  # None when the split is unlabeled (R6.2)
    mean_confidence: float
    total_latency_ms: float
    per_node_latency_ms: dict[str, float]
    completed_predictions: int
    peak_memory_bytes: int


class RunResult(BaseModel):
    run_id: str
    revision_id: str
    split: str
    predictions: list[Prediction]
    vital_signs: VitalSigns
    executed_node_ids: list[str]
    degraded: bool
    failed_node_ids: list[str]


class RunEvent(BaseModel):
    event_type: Literal[
        "run_started", "node_state", "health", "active_revision_changed",
        "transplant_step", "reconstruction_step", "run_completed", "injection",
    ]
    revision_id: str
    run_id: str | None
    node_ids: list[str]
    timestamp: str  # ISO-8601
    payload: dict


class EventEmitter(Protocol):
    def __call__(self, event: RunEvent) -> None: ...
