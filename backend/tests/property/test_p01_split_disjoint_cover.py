# Feature: dovetail-mvp, Property 01: Splits are a disjoint cover
"""**Validates: Requirements 1.3**"""

from itertools import combinations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.scenario import partition_rows

NAMES = ("train", "validation", "test", "history")


@st.composite
def proportions(draw):
    weights = draw(st.lists(st.integers(1, 100), min_size=4, max_size=4))
    total = sum(weights)
    return {name: w / total for name, w in zip(NAMES, weights, strict=True)}


@settings(max_examples=100)
@given(
    n_rows=st.integers(min_value=4, max_value=2000),
    props=proportions(),
    seed=st.integers(min_value=0, max_value=2**32 - 1),
)
def test_splits_are_disjoint_cover(n_rows, props, seed):
    parts = partition_rows(n_rows, props, seed)

    assert list(parts) == list(NAMES)
    for a, b in combinations(parts.values(), 2):
        assert np.intersect1d(a, b).size == 0
    combined = np.concatenate(list(parts.values()))
    assert combined.size == n_rows  # each row appears exactly once
    assert np.array_equal(np.sort(combined), np.arange(n_rows))
