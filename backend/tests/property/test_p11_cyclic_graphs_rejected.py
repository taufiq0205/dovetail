# Feature: dovetail-mvp, Property 11: Cyclic graphs are rejected
"""Validates: Requirements 4.4"""
import networkx as nx
from fakes import FEATURE_SCHEMA, default_registry
from hypothesis import given, settings
from strategies import mutated_graph_specs

from dovetail.domain.validation import validate_graph


def _on_cycle(g: nx.DiGraph, node: str) -> bool:
    if g.has_edge(node, node):
        return True
    return any(node in scc and len(scc) > 1 for scc in nx.strongly_connected_components(g))


@settings(max_examples=100)
@given(mutated_graph_specs("CYCLE"))
def test_cyclic_graph_is_rejected(case):
    spec, _ = case
    g = nx.DiGraph([(e.source_node, e.target_node) for e in spec.edges])
    assert not nx.is_directed_acyclic_graph(g)

    result = validate_graph(spec, default_registry(), FEATURE_SCHEMA)

    assert not result.accepted
    cycles = [e for e in result.errors if e.code == "CYCLE"]
    assert len(cycles) == 1
    assert cycles[0].node_ids
    assert all(_on_cycle(g, n) for n in cycles[0].node_ids)
