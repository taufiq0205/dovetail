"""Inference_History record and JSON codec (R7)."""
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class HistoryRecord:
    run_id: str
    revision_id: str
    node_id: str
    organ_id: str
    organ_version: int
    row_index: int
    inputs: dict[str, float]
    predicted_class: str
    proba: list[float] | None = None
    class_ordering: list[str] | None = None


def encode(value) -> str:
    # json uses repr for floats, which round-trips exactly.
    return json.dumps(value, allow_nan=True)


def decode(text: str):
    return json.loads(text)
