# Feature: dovetail-mvp, Property 39: Agreement metrics are well-formed
"""Validates: Requirements 14.1"""
from collections import Counter

from hypothesis import given, settings, strategies as st

from dovetail.domain.history import HistoryRecord
from dovetail.domain.reconstruction import agreement, majority_prediction_agreement

classes = st.sampled_from(["a", "b", "c", "d"])
pairs = st.integers(0, 50).flatmap(
    lambda n: st.tuples(st.lists(classes, min_size=n, max_size=n), st.lists(classes, min_size=n, max_size=n))
)


def _records(labels):
    return [
        HistoryRecord("r", "v", "n", "o", 1, i, {}, c) for i, c in enumerate(labels)
    ]


@settings(max_examples=100)
@given(pairs)
def test_agreement_in_unit_interval(pair):
    student, recorded = pair
    assert 0.0 <= agreement(student, recorded) <= 1.0


@settings(max_examples=100)
@given(st.lists(classes, max_size=50))
def test_agreement_of_identical_sequences_is_one(seq):
    assert agreement(seq, list(seq)) == (1.0 if seq else 0.0)


@settings(max_examples=100)
@given(st.lists(classes, min_size=1, max_size=50), st.lists(classes, min_size=1, max_size=50))
def test_majority_agreement_is_holdout_fraction_of_majority_class(train, holdout):
    result = majority_prediction_agreement(_records(train), _records(holdout))
    assert 0.0 <= result <= 1.0
    counts = Counter(train)
    top = max(counts.values())
    # Ties may resolve to any maximal class; the result must match one of them.
    expected = {holdout.count(c) / len(holdout) for c, n in counts.items() if n == top}
    assert result in expected
