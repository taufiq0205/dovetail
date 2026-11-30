# Feature: dovetail-mvp, Property 06: Organ training is deterministic
"""Validates: Requirements 2.5."""

import numpy as np
import pandas as pd
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from dovetail.services.trainer import BASE_ORGANS, fit_family


@st.composite
def datasets(draw):
    n_rows = draw(st.integers(min_value=8, max_value=60))
    n_features = draw(st.integers(min_value=1, max_value=4))
    n_classes = draw(st.integers(min_value=2, max_value=3))
    data_seed = draw(st.integers(min_value=0, max_value=2**32 - 1))
    rng = np.random.default_rng(data_seed)
    X = pd.DataFrame(
        rng.normal(size=(n_rows, n_features)), columns=[f"f{i}" for i in range(n_features)]
    )
    # Guarantee every class appears at least twice, shuffle the rest.
    y = np.concatenate(
        [np.repeat(np.arange(n_classes), 2), rng.integers(0, n_classes, n_rows - 2 * n_classes)]
    )
    rng.shuffle(y)
    return X, pd.Series(y, name="label")


@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(data=datasets(), seed=st.integers(min_value=0, max_value=2**31 - 1))
def test_training_is_deterministic(data, seed):
    X, y = data
    for family in BASE_ORGANS.values():
        a = fit_family(family, X, y, seed)
        b = fit_family(family, X, y, seed)
        assert np.array_equal(a.predict(X), b.predict(X))
        assert np.array_equal(a.predict_proba(X), b.predict_proba(X))
