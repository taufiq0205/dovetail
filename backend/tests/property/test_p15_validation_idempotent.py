# Feature: dovetail-mvp, Property 15: Validation is idempotent
"""Validates: Requirements 4.8"""
from fakes import FEATURE_SCHEMA, default_registry
from hypothesis import given, settings
from hypothesis import strategies as st
from strategies import MUTATORS, graph_specs, mutated_graph_specs

from dovetail.domain.validation import validate_graph

any_graph = st.one_of(
    graph_specs(),
    *(mutated_graph_specs(code).map(lambda case: case[0]) for code in MUTATORS),
)


@settings(max_examples=100)
@given(any_graph)
def test_validating_twice_gives_same_outcome_and_errors(spec):
    registry = default_registry()

    first = validate_graph(spec, registry, FEATURE_SCHEMA)
    second = validate_graph(spec, registry, FEATURE_SCHEMA)

    assert first.accepted == second.accepted
    assert first.errors == second.errors  # same errors, same order
    assert first.accepted == (not first.errors)
