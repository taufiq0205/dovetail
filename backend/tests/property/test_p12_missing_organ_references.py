# Feature: dovetail-mvp, Property 12: Missing organ references are rejected
"""Validates: Requirements 4.5"""
from fakes import FEATURE_SCHEMA, default_registry
from hypothesis import given, settings
from hypothesis import strategies as st
from strategies import mutated_graph_specs

from dovetail.domain.validation import validate_graph


def _missing_errors(spec):
    result = validate_graph(spec, default_registry(), FEATURE_SCHEMA)
    assert not result.accepted
    return [e for e in result.errors if e.code == "MISSING_ORGAN"]


@settings(max_examples=100)
@given(mutated_graph_specs("MISSING_ORGAN"))
def test_unknown_organ_id_is_rejected(case):
    spec, i = case
    node = next(n for n in spec.nodes if n.node_id == f"organ_{i}")

    errors = _missing_errors(spec)

    assert len(errors) == 1
    assert errors[0].node_ids == (node.node_id,)
    assert f"{node.organ_id} v{node.organ_version}" in errors[0].detail


@settings(max_examples=100)
@given(mutated_graph_specs("MISSING_ORGAN"), st.integers(2, 99))
def test_unknown_organ_version_is_rejected(case, version):
    spec, i = case
    # Known organ id, version absent from the registry.
    nodes = [
        n.model_copy(update={"organ_id": f"organ_{i}", "organ_version": version})
        if n.node_id == f"organ_{i}" else n
        for n in spec.nodes
    ]
    spec = spec.model_copy(update={"nodes": nodes})

    errors = _missing_errors(spec)

    assert len(errors) == 1
    assert errors[0].node_ids == (f"organ_{i}",)
    assert f"organ_{i} v{version}" in errors[0].detail
