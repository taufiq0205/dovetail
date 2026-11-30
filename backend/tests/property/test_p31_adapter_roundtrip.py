# Feature: dovetail-mvp, Property 31: Adapter class reordering round-trip
"""Validates: Requirements 11.5"""
import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from dovetail.domain.adapter import Adapter


@st.composite
def adapters_and_probs(draw):
    n_classes = draw(st.integers(1, 8))
    n_features = draw(st.integers(1, 8))
    n_rows = draw(st.integers(1, 10))
    adapter = Adapter(
        feature_permutation=draw(st.permutations(range(n_features))),
        class_permutation=draw(st.permutations(range(n_classes))),
    )
    probs = draw(
        arrays(
            np.float64,
            (n_rows, n_classes),
            elements=st.floats(0, 1, allow_nan=False),
        )
    )
    return adapter, probs


@settings(max_examples=100, deadline=None)
@given(data=adapters_and_probs())
def test_apply_classes_then_inverse_returns_original(data):
    adapter, probs = data
    restored = adapter.inverse().apply_classes(adapter.apply_classes(probs))
    np.testing.assert_array_equal(restored, probs)
