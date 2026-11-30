# Feature: dovetail-mvp, Property 17: Combiner computes the aligned mean
"""**Validates: Requirements 5.4**"""

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.combiner import align_to_canonical, combine


@st.composite
def organs_st(draw):
    n_classes = draw(st.integers(2, 6))
    n_rows = draw(st.integers(1, 8))
    canonical = [f"c{i}" for i in range(n_classes)]
    organs = []
    for _ in range(draw(st.integers(1, 5))):
        ordering = draw(st.permutations(canonical))
        raw = np.array(
            draw(
                st.lists(
                    st.lists(st.integers(1, 1000), min_size=n_classes, max_size=n_classes),
                    min_size=n_rows,
                    max_size=n_rows,
                )
            ),
            dtype=float,
        )
        organs.append((list(ordering), raw / raw.sum(axis=1, keepdims=True)))
    return canonical, organs


@settings(max_examples=100)
@given(organs_st())
def test_combiner_computes_aligned_mean(case):
    canonical, organs = case
    aligned = [align_to_canonical(p, order, canonical) for order, p in organs]
    mean, labels = combine(aligned, canonical)

    # Expected mean computed per class name, independent of column positions.
    for j, cls in enumerate(canonical):
        expected = np.mean([p[:, order.index(cls)] for order, p in organs], axis=0)
        np.testing.assert_allclose(mean[:, j], expected, atol=1e-12)

    assert (mean >= 0).all()
    np.testing.assert_allclose(mean.sum(axis=1), 1.0, atol=1e-9)
    assert list(labels) == [canonical[i] for i in np.argmax(mean, axis=1)]
