# Feature: dovetail-mvp, Property 05: Artifact serialization round-trip
"""Validates: Requirements 2.4"""

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.organs import OrganMetadata
from dovetail.services.registry import ModelRegistry
from dovetail.services.trainer import BASE_ORGANS, fit_family


@st.composite
def _datasets(draw):
    n_features = draw(st.integers(1, 4))
    n_classes = draw(st.integers(2, 3))
    n_rows = draw(st.integers(n_classes * 6, 40))
    seed = draw(st.integers(0, 2**16))
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(
        rng.normal(size=(n_rows, n_features)), columns=[f"f{i}" for i in range(n_features)]
    )
    # Every class appears at least 6 times; the rest are random.
    y = np.concatenate(
        [np.repeat(np.arange(n_classes), 6), rng.integers(0, n_classes, n_rows - n_classes * 6)]
    )
    return X, pd.Series(y, name="label"), seed


@settings(max_examples=100, deadline=None)
@given(data=_datasets(), organ_id=st.sampled_from(sorted(BASE_ORGANS)))
def test_loaded_estimator_matches_in_memory(data, organ_id):
    X, y, seed = data
    family = BASE_ORGANS[organ_id]
    pipe = fit_family(family, X, y, seed)
    meta = OrganMetadata(
        organ_id=organ_id,
        version=0,
        model_family=family,
        feature_schema=list(X.columns),
        class_ordering=[str(c) for c in pipe[-1].classes_],
        artifact_location="",
        availability="available",
    )
    with tempfile.TemporaryDirectory() as tmp:
        reg = ModelRegistry(Path(tmp))
        stored = reg.register(pipe, meta)
        loaded = reg.load_estimator(stored.organ_id, stored.version)
        assert np.allclose(loaded.predict_proba(X), pipe.predict_proba(X))
