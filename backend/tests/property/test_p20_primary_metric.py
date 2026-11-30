# Feature: dovetail-mvp, Property 20: Primary metric is well-formed
"""**Validates: Requirements 6.2**"""

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.metrics import primary_metric

KINDS = st.sampled_from(["accuracy", "macro_f1"])


@st.composite
def labels_and_preds(draw):
    n_classes = draw(st.integers(1, 6))
    n = draw(st.integers(1, 100))
    cls = st.integers(0, n_classes - 1)
    y_true = draw(st.lists(cls, min_size=n, max_size=n))
    y_pred = draw(st.lists(cls, min_size=n, max_size=n))
    return np.array(y_true), np.array(y_pred)


@settings(max_examples=100)
@given(data=labels_and_preds(), kind=KINDS)
def test_metric_in_unit_interval_and_one_iff_all_match(data, kind):
    y_true, y_pred = data
    score = primary_metric(y_true, y_pred, kind)

    assert 0.0 <= score <= 1.0
    assert (score == 1.0) == bool(np.array_equal(y_true, y_pred))


@settings(max_examples=100)
@given(data=labels_and_preds(), kind=KINDS)
def test_identical_predictions_score_one(data, kind):
    y_true, _ = data
    assert primary_metric(y_true, y_true.copy(), kind) == 1.0


def test_unknown_kind_rejected():
    with pytest.raises(ValueError):
        primary_metric([0, 1], [0, 1], "auc")
