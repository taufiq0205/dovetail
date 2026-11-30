# Feature: dovetail-mvp, Property 13: Feature-schema mismatches are rejected
"""Validates: Requirements 4.6"""
from fakes import CLASS_ORDERING, FEATURE_SCHEMA, default_registry
from hypothesis import given, settings
from strategies import graph_specs, mutate_schema_mismatch, mutated_graph_specs

from dovetail.domain.validation import validate_graph


def _schema_errors(spec, registry):
    result = validate_graph(spec, registry, FEATURE_SCHEMA)
    assert not result.accepted
    return [e for e in result.errors if e.code == "FEATURE_SCHEMA_MISMATCH"]


@settings(max_examples=100)
@given(mutated_graph_specs("FEATURE_SCHEMA_MISMATCH"))
def test_schema_mismatch_reports_node_and_feature_names(case):
    spec, i = case

    errors = _schema_errors(spec, default_registry())

    assert len(errors) == 1
    assert errors[0].node_ids == (f"organ_{i}",)
    # stale_organ's schema differs from the Preprocessor's by the extra column.
    assert "extra" in errors[0].detail


@settings(max_examples=100)
@given(graph_specs())
def test_reordered_schema_is_rejected_with_all_names(spec):
    registry = default_registry()
    registry.add("reordered", 1, FEATURE_SCHEMA[::-1], CLASS_ORDERING)
    spec = mutate_schema_mismatch(spec, 0)
    spec = spec.model_copy(update={"nodes": [
        n.model_copy(update={"organ_id": "reordered"}) if n.node_id == "organ_0" else n
        for n in spec.nodes
    ]})

    errors = _schema_errors(spec, registry)

    assert len(errors) == 1
    assert errors[0].node_ids == ("organ_0",)
    assert all(name in errors[0].detail for name in FEATURE_SCHEMA)
