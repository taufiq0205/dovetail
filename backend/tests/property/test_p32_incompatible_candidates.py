# Feature: dovetail-mvp, Property 32: Incompatible candidates are rejected
"""Validates: Requirements 11.3"""
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from dovetail.domain.adapter import IncompatibleCandidateError, build_adapter
from dovetail.domain.organs import OrganMetadata


def _meta(features, classes) -> OrganMetadata:
    return OrganMetadata(
        organ_id="o",
        version=1,
        model_family="x",
        feature_schema=features,
        class_ordering=classes,
        artifact_location="a",
        availability="available",
    )


@st.composite
def _name_lists(draw, prefix):
    """(target, candidate): candidate is a reordering of target with some names
    dropped and some foreign names added."""
    target = [f"{prefix}{i}" for i in range(draw(st.integers(1, 6)))]
    kept = [n for n in target if draw(st.booleans())]
    extras = [f"{prefix}_extra{i}" for i in range(draw(st.integers(0, 3)))]
    candidate = draw(st.permutations(kept + extras))
    return target, list(draw(st.permutations(target))), candidate


@st.composite
def incompatible_pairs(draw):
    tf, tf_shuffled, cf = draw(_name_lists("f"))
    tc, tc_shuffled, cc = draw(_name_lists("c"))
    assume(set(tf) != set(cf) or set(tc) != set(cc))
    return _meta(cf, cc), _meta(tf_shuffled, tc_shuffled)


@settings(max_examples=100, deadline=None)
@given(pair=incompatible_pairs())
def test_set_differences_raise_and_report_every_difference(pair):
    candidate, target = pair
    with pytest.raises(IncompatibleCandidateError) as ei:
        build_adapter(candidate, target)
    err = ei.value

    cf, tf = set(candidate.feature_schema), set(target.feature_schema)
    cc, tc = set(candidate.class_ordering), set(target.class_ordering)
    assert set(err.missing_features) == cf ^ tf
    assert set(err.mismatched_classes) == cc ^ tc
