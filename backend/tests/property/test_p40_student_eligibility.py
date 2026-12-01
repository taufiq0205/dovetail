# Feature: dovetail-mvp, Property 40: Student eligibility follows agreement comparison
"""**Validates: Requirements 14.2, 14.3**"""
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.reconstruction import is_eligible

unit = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)


@settings(max_examples=100)
@given(agreement=unit, majority=unit)
def test_eligible_iff_strictly_greater(agreement, majority):
    assert is_eligible(agreement, majority) is (agreement > majority)


@settings(max_examples=100)
@given(value=unit)
def test_equal_agreement_is_not_eligible(value):
    assert is_eligible(value, value) is False
