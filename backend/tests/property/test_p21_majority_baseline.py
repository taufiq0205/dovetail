# Feature: dovetail-mvp, Property 21: Majority-class baseline matches the training-majority frequency
"""**Validates: Requirements 6.3**"""
import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st
from dovetail.domain.metrics import majority_class_baseline

_labels = st.lists(st.integers(0, 4), min_size=1, max_size=60)


@settings(max_examples=100, deadline=None)
@given(train=_labels, test=_labels)
def test_accuracy_baseline_is_majority_frequency(train, test):
    classes, counts = np.unique(train, return_counts=True)
    majority = classes[np.argmax(counts)]
    expected = float(np.mean(np.asarray(test) == majority))
    assert majority_class_baseline(train, test, "accuracy") == expected


@settings(max_examples=100, deadline=None)
@given(train=_labels, test=_labels)
def test_macro_f1_baseline_is_well_formed(train, test):
    value = majority_class_baseline(train, test, "macro_f1")
    assert 0.0 <= value <= 1.0
    assert value == majority_class_baseline(train, test, "macro_f1")
