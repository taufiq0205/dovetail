"""Primary metric, majority-class baseline, and mean confidence (R6)."""
from typing import Literal
import numpy as np
from sklearn.metrics import accuracy_score, f1_score

MetricKind = Literal["accuracy", "macro_f1"]


def primary_metric(y_true, y_pred, kind: MetricKind) -> float:
    """Score in [0, 1]. Raises ValueError for an unknown kind."""
    if kind == "accuracy":
        return float(accuracy_score(y_true, y_pred))
    if kind == "macro_f1":
        return float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    raise ValueError(f"Unknown primary metric: {kind}")


def majority_class_baseline(train_labels, test_labels, kind: MetricKind) -> float:
    """Primary metric of predicting the training-majority class for every test row."""
    classes, counts = np.unique(np.asarray(train_labels), return_counts=True)
    majority = classes[np.argmax(counts)]  # ties resolve to the smallest label
    test = np.asarray(test_labels)
    return primary_metric(test, np.full(test.shape, majority), kind)


def mean_confidence(probs) -> float:
    """Mean of the per-row maximum class probability."""
    return float(np.asarray(probs).max(axis=1).mean())
