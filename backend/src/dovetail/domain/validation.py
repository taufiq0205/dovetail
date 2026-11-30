"""Graph_Validator: pure checks on a Graph_Spec in a fixed order (R4)."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import networkx as nx

from dovetail.domain.graph import GraphSpec


@dataclass(frozen=True)
class ValidationError:
    code: str
    node_ids: tuple[str, ...]
    edge_id: str | None
    detail: str


@dataclass(frozen=True)
class ValidationResult:
    accepted: bool
    errors: tuple[ValidationError, ...]


class OrganEntry(Protocol):
    feature_schema: Sequence[str]
    class_ordering: Sequence[str]


class RegistrySnapshot(Protocol):
    def lookup(self, organ_id: str, version: int) -> OrganEntry | None: ...


def validate_graph(
    spec: GraphSpec, registry: RegistrySnapshot, feature_schema: Sequence[str]
) -> ValidationResult:
    """`feature_schema` is the Preprocessor's emitted schema (the Scenario columns)."""
    nodes = {n.node_id: n for n in spec.nodes}
    errors: list[ValidationError] = []

    def err(code, node_ids, detail, edge_id=None):
        return ValidationError(code, tuple(node_ids), edge_id, detail)

    def port_type(node_id, port_name, side):
        node = nodes.get(node_id)
        for p in getattr(node, side, []) if node else []:
            if p.name == port_name:
                return p.port_type
        return None

    # 1. BAD_CONTRACT
    found = []
    for node_id, c in sorted(Counter(n.node_id for n in spec.nodes).items()):
        if c > 1:
            found.append(err("BAD_CONTRACT", [node_id], "duplicate node id"))
    for edge_id, c in sorted(Counter(e.edge_id for e in spec.edges).items()):
        if c > 1:
            found.append(err("BAD_CONTRACT", [], "duplicate edge id", edge_id))
    for n in sorted(spec.nodes, key=lambda n: n.node_id):
        for side in ("inputs", "outputs"):
            names = Counter(p.name for p in getattr(n, side))
            for name, c in sorted(names.items()):
                if c > 1:
                    found.append(
                        err("BAD_CONTRACT", [n.node_id], f"duplicate {side} port {name}")
                    )
        if n.kind == "Organ_Node" and (n.organ_id is None or n.organ_version is None):
            found.append(
                err("BAD_CONTRACT", [n.node_id], "Organ_Node lacks organ reference")
            )
    for e in sorted(spec.edges, key=lambda e: e.edge_id):
        if port_type(e.source_node, e.source_port, "outputs") is None:
            found.append(
                err("BAD_CONTRACT", [e.source_node], "unknown source port", e.edge_id)
            )
        if port_type(e.target_node, e.target_port, "inputs") is None:
            found.append(
                err("BAD_CONTRACT", [e.target_node], "unknown target port", e.edge_id)
            )
    errors += found

    # 2. UNCONNECTED_PORT
    wired = {(e.target_node, e.target_port) for e in spec.edges}
    for n in sorted(spec.nodes, key=lambda n: n.node_id):
        for p in sorted(n.inputs, key=lambda p: p.name):
            if (n.node_id, p.name) not in wired:
                errors.append(
                    err("UNCONNECTED_PORT", [n.node_id], f"input port {p.name} has no edge")
                )

    # 3. PORT_TYPE_MISMATCH
    for e in sorted(spec.edges, key=lambda e: e.edge_id):
        src = port_type(e.source_node, e.source_port, "outputs")
        dst = port_type(e.target_node, e.target_port, "inputs")
        if src and dst and src != dst:
            errors.append(
                err(
                    "PORT_TYPE_MISMATCH",
                    [e.source_node, e.target_node],
                    f"source {src} != target {dst}",
                    e.edge_id,
                )
            )

    # 4 + 5. MISSING_ORGAN, FEATURE_SCHEMA_MISMATCH
    organ_nodes = sorted(
        (n for n in spec.nodes if n.kind == "Organ_Node" and n.organ_id is not None
         and n.organ_version is not None),
        key=lambda n: n.node_id,
    )
    entries = {n.node_id: registry.lookup(n.organ_id, n.organ_version) for n in organ_nodes}
    for n in organ_nodes:
        if entries[n.node_id] is None:
            errors.append(
                err("MISSING_ORGAN", [n.node_id], f"{n.organ_id} v{n.organ_version}")
            )
    expected = list(feature_schema)
    for n in organ_nodes:
        entry = entries[n.node_id]
        if entry is not None and list(entry.feature_schema) != expected:
            names = sorted(set(entry.feature_schema) ^ set(expected)) or list(
                entry.feature_schema
            )  # same names, different order: report them all
            errors.append(
                err("FEATURE_SCHEMA_MISMATCH", [n.node_id], ", ".join(names))
            )

    # 6. CYCLE (sorted insertion keeps find_cycle deterministic)
    g = nx.DiGraph()
    g.add_nodes_from(sorted(nodes))
    g.add_edges_from(
        sorted((e.source_node, e.target_node) for e in spec.edges
               if e.source_node in nodes and e.target_node in nodes)
    )
    if not nx.is_directed_acyclic_graph(g):
        cycle = sorted({u for u, _ in nx.find_cycle(g)})
        errors.append(err("CYCLE", cycle, "directed cycle"))

    return ValidationResult(not errors, tuple(errors))
