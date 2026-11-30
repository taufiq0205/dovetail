# Feature: dovetail-mvp, Property 02: Split assignment is deterministic
"""**Validates: Requirements 1.4**"""

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.scenario import partition_rows


@st.composite
def proportions_st(draw):
    k = draw(st.integers(min_value=2, max_value=4))
    weights = draw(st.lists(st.integers(1, 100), min_size=k, max_size=k))
    total = sum(weights)
    return {f"split{i}": w / total for i, w in enumerate(weights)}


@settings(max_examples=100)
@given(
    n_rows=st.integers(min_value=1, max_value=500),
    proportions=proportions_st(),
    seed=st.integers(min_value=0, max_value=2**32 - 1),
)
def test_partition_rows_is_deterministic(n_rows, proportions, seed):
    first = partition_rows(n_rows, proportions, seed)
    second = partition_rows(n_rows, proportions, seed)

    assert first.keys() == second.keys()
    for name in first:
        np.testing.assert_array_equal(first[name], second[name])
