# Feature: dovetail-mvp, Property 10: Port-type-mismatched edges are rejected
"""Validates: Requirements 4.3"""
from fakes import FEATURE_SCHEMA, default_registry
from hypothesis import given, settings
from strategies import CP, FM, mutated_graph_specs

from dovetail.domain.validation import validate_graph


@settings(max_examples=100)
@given(mutated_graph_specs("PORT_TYPE_MISMATCH"))
def test_port_type_mismatched_edge_is_rejected(case):
    spec, i = case
    mutated_edge = next(e for e in spec.edges if e.target_node == f"organ_{i}")

    result = validate_graph(spec, default_registry(), FEATURE_SCHEMA)

    assert not result.accepted
    hits = [
        e
        for e in result.errors
        if e.code == "PORT_TYPE_MISMATCH" and e.edge_id == mutated_edge.edge_id
    ]
    assert len(hits) == 1
    assert FM in hits[0].detail and CP in hits[0].detail
