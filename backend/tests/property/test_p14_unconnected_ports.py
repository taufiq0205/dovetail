# Feature: dovetail-mvp, Property 14: Unconnected required ports are rejected
"""Validates: Requirements 4.7"""
from fakes import FEATURE_SCHEMA, default_registry
from hypothesis import given, settings
from strategies import graph_specs, mutate_dropped_edge, mutated_graph_specs

from dovetail.domain.validation import validate_graph


@settings(max_examples=100)
@given(mutated_graph_specs("UNCONNECTED_PORT"))
def test_dropped_edge_reports_node_and_port(case):
    spec, i = case

    result = validate_graph(spec, default_registry(), FEATURE_SCHEMA)

    assert not result.accepted
    errors = [e for e in result.errors if e.code == "UNCONNECTED_PORT"]
    assert len(errors) == 1
    assert errors[0].node_ids == (f"organ_{i}",)
    assert "port in " in errors[0].detail  # organ input port is named "in"


@settings(max_examples=100)
@given(graph_specs())
def test_unmutated_graph_has_no_unconnected_port(spec):
    result = validate_graph(spec, default_registry(), FEATURE_SCHEMA)

    assert not [e for e in result.errors if e.code == "UNCONNECTED_PORT"]
    assert mutate_dropped_edge(spec, 0) != spec
