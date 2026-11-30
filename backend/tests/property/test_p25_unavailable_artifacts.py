# Feature: dovetail-mvp, Property 25: Unavailable artifacts raise on access
"""Validates: Requirements 8.2, 8.3"""

import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from sklearn.dummy import DummyClassifier

from dovetail.domain.organs import ArtifactUnavailableError, OrganMetadata
from dovetail.services.registry import ModelRegistry

_ids = st.text(alphabet="abcdefghij_", min_size=1, max_size=8)


def _register(reg: ModelRegistry, organ_id: str, n_features: int, avail: str):
    est = DummyClassifier(strategy="most_frequent").fit(
        [[0.0] * n_features, [1.0] * n_features], [0, 1]
    )
    meta = OrganMetadata(
        organ_id=organ_id,
        version=0,
        model_family="dummy",
        feature_schema=[f"f{i}" for i in range(n_features)],
        class_ordering=["0", "1"],
        artifact_location="",
        availability=avail,
    )
    return reg.register(est, meta)


@settings(max_examples=100, deadline=None)
@given(organ_id=_ids, n_features=st.integers(1, 4), mode=st.sampled_from(["flag", "missing"]))
def test_unavailable_artifacts_raise_and_recover(organ_id, n_features, mode):
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp)
        reg = ModelRegistry(data_dir)
        stored = _register(reg, organ_id, n_features, "available")
        key = (stored.organ_id, stored.version)
        assert reg.load_estimator(*key) is not None

        if mode == "flag":
            reg.set_availability(*key, "unavailable")
        else:
            (data_dir / stored.artifact_location).rename(data_dir / "moved.joblib")
        with pytest.raises(ArtifactUnavailableError):
            reg.load_estimator(*key)

        # Restore: flip flag back / move file back, then it loads again.
        if mode == "flag":
            reg.set_availability(*key, "available")
        else:
            (data_dir / "moved.joblib").rename(data_dir / stored.artifact_location)
        assert reg.load_estimator(*key) is not None


@settings(max_examples=100, deadline=None)
@given(organ_id=_ids)
def test_registered_unavailable_raises_until_available(organ_id):
    with tempfile.TemporaryDirectory() as tmp:
        reg = ModelRegistry(Path(tmp))
        stored = _register(reg, organ_id, 2, "unavailable")
        key = (stored.organ_id, stored.version)
        with pytest.raises(ArtifactUnavailableError):
            reg.load_estimator(*key)
        reg.set_availability(*key, "available")
        assert reg.load_estimator(*key) is not None
