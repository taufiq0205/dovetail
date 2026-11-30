# Feature: dovetail-mvp, Property 01: Splits are a disjoint cover
"""**Validates: Requirements 1.3**"""

from itertools import combinations

import numpy as np
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from dovetail.domain.scenario import partition_rows

NAMES = ("train", "validation", "test", "history")


@st.composite
def proportions(draw):
    weights = draw(st.lists(st.integers(0, 100), min_size=4, max_size=4))
    total = sum(weights)
    assume(total > 0)
    return {name: w / total for name, w in zip(NAMES, weights, strict=True)}


@settings(max_examples=100)
@given(
    n_rows=st.integers(min_value=0, max_value=2000),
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


@pytest.mark.parametrize("n_rows", [0, 1, 2, 3])
def test_tiny_and_zero_weight_splits(n_rows):
    props = {"train": 1.0, "validation": 0.0, "test": 0.0, "history": 0.0}
    parts = partition_rows(n_rows, props, 0)
    assert [len(v) for v in parts.values()] == [n_rows, 0, 0, 0]
    assert np.array_equal(
        np.sort(np.concatenate(list(parts.values()))), np.arange(n_rows)
    )


def test_negative_n_rows_rejected():
    with pytest.raises(ValueError):
        partition_rows(-1, {"train": 1.0}, 0)
