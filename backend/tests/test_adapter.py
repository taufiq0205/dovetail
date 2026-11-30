import numpy as np
import pytest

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


def test_permuted_orderings_align_to_target():
    target = _meta(["a", "b", "c"], ["x", "y", "z"])
    cand = _meta(["c", "a", "b"], ["z", "x", "y"])
    ad = build_adapter(cand, target)
    X = np.array([[1, 2, 3]])  # target order a,b,c
    assert ad.apply_features(X).tolist() == [[3, 1, 2]]  # candidate order c,a,b
    probs = np.array([[0.1, 0.2, 0.7]])  # candidate order z,x,y
    assert ad.apply_classes(probs).tolist() == [[0.2, 0.7, 0.1]]  # x,y,z
    assert ad.inverse().apply_classes(ad.apply_classes(probs)).tolist() == probs.tolist()
    assert ad.inverse().apply_features(ad.apply_features(X)).tolist() == X.tolist()


def test_differing_sets_rejected_with_details():
    target = _meta(["a", "b"], ["x", "y"])
    cand = _meta(["a", "q"], ["x", "w"])
    with pytest.raises(IncompatibleCandidateError) as ei:
        build_adapter(cand, target)
    assert "b" in ei.value.missing_features
    assert set(ei.value.mismatched_classes) == {"y", "w"}
