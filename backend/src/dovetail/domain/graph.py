"""Graph_Spec model, parser, and canonical printer (R3)."""

import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

PortType = Literal[
    "TabularFrame", "FeatureMatrix", "ClassProbabilities", "ClassPredictions"
]
NodeKind = Literal["Data_Source", "Preprocessor", "Organ_Node", "Combiner", "Output"]


class _Strict(BaseModel):
    # Unknown keys are schema violations at every level, so printing is lossless.
    model_config = ConfigDict(extra="forbid")


class Port(_Strict):
    name: str
    port_type: PortType


class NodeContract(_Strict):
    node_id: str
    kind: NodeKind
    inputs: list[Port]
    outputs: list[Port]
    organ_id: str | None = None  # set for Organ_Node
    organ_version: int | None = None  # set for Organ_Node (R3.5)


class EdgeSpec(_Strict):
    edge_id: str
    source_node: str
    source_port: str
    target_node: str
    target_port: str


class GraphSpec(_Strict):
    nodes: list[NodeContract]
    edges: list[EdgeSpec]


@dataclass(frozen=True)
class GraphSpecViolation:
    path: str  # JSON path, e.g. "$.nodes[2].kind"
    message: str


class GraphSpecError(Exception):
    """Raised when a document is malformed or violates the Graph_Spec schema."""

    def __init__(self, violations: list[GraphSpecViolation]) -> None:
        super().__init__("; ".join(f"{v.path}: {v.message}" for v in violations))
        self.violations = violations


def _json_path(loc: tuple[int | str, ...]) -> str:
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in loc)


def parse_graph_spec(doc: object) -> GraphSpec:
    """Parse a JSON document (already decoded) into a GraphSpec (R3.1, R3.2)."""
    try:
        return GraphSpec.model_validate(doc)
    except ValidationError as exc:
        raise GraphSpecError(
            [GraphSpecViolation(_json_path(e["loc"]), e["msg"]) for e in exc.errors()]
        ) from exc


def print_graph_spec(spec: GraphSpec) -> dict:
    """Canonical JSON: nodes by node_id, edges by edge_id, keys sorted (R3.3)."""
    canonical = spec.model_copy(
        update={
            "nodes": sorted(spec.nodes, key=lambda n: n.node_id),
            "edges": sorted(spec.edges, key=lambda e: e.edge_id),
        }
    )
    data = canonical.model_dump(mode="json", exclude_none=True)
    return json.loads(json.dumps(data, sort_keys=True))
