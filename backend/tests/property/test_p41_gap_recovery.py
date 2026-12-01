# Feature: dovetail-mvp, Property 41: Gap recovery formula with undefined guard
"""Validates: Requirements 14.5, 14.6"""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.reconstruction import gap_recovery, meets_recovery_threshold

score = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)


@settings(max_examples=100)
@given(baseline=score, degraded=score, reconstructed=score)
def test_gap_recovery_formula_or_undefined(baseline, degraded, reconstructed):
    result = gap_recovery(baseline, degraded, reconstructed)
    if baseline > degraded:
        assert result is not None
        assert math.isclose(
            result,
            (reconstructed - degraded) / (baseline - degraded),
            rel_tol=1e-9,
            abs_tol=1e-12,
        )
    else:
        assert result is None


@settings(max_examples=100)
@given(
    gap=st.one_of(st.none(), st.floats(min_value=-2, max_value=2, allow_nan=False)),
    threshold=st.floats(min_value=0.0, max_value=1.0, allow_nan=False),
)
def test_threshold_false_when_undefined(gap, threshold):
    expected = gap is not None and gap >= threshold
    assert meets_recovery_threshold(gap, threshold) is expected
