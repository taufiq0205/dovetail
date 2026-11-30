# Feature: dovetail-mvp, Property 30: Adapter aligns candidate probabilities to the target ordering
"""Validates: Requirements 11.2, 11.4"""
import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.adapter import build_adapter
from dovetail.domain.organs import OrganMetadata


def _meta(features, classes):
    return OrganMetadata(
        organ_id="o",
        version=1,
        model_family="logistic_regression",
        feature_schema=features,
        class_ordering=classes,
        artifact_location="x",
        availability="available",
    )


@st.composite
def cases(draw):
    n_cls = draw(st.integers(2, 6))
    classes = [f"c{i}" for i in range(n_cls)]
    cand_classes = draw(st.permutations(classes))
    n_feat = draw(st.integers(1, 6))
    feats = [f"f{i}" for i in range(n_feat)]
    cand_feats = draw(st.permutations(feats))
    # Candidate probabilities, one row per sample, in the candidate's class order.
    rows = draw(st.integers(1, 5))
    probs = draw(
        st.lists(
            st.lists(st.floats(0, 1), min_size=n_cls, max_size=n_cls),
            min_size=rows,
            max_size=rows,
        )
    )
    return classes, list(cand_classes), feats, list(cand_feats), np.array(probs)


@settings(max_examples=100, deadline=None)
@given(case=cases())
def test_adapter_aligns_probabilities_to_target_ordering(case):
    classes, cand_classes, feats, cand_feats, probs = case
    adapter = build_adapter(_meta(cand_feats, cand_classes), _meta(feats, classes))
    out = adapter.apply_classes(probs)
    assert out.shape == probs.shape
    for i, label in enumerate(classes):
        np.testing.assert_array_equal(out[:, i], probs[:, cand_classes.index(label)])
