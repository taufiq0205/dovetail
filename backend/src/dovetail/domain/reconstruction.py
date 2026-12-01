"""Pure reconstruction rules: history partition, agreement, eligibility, gap recovery (R13, R14)."""
from collections import Counter
from collections.abc import Sequence

import numpy as np

from dovetail.domain.history import HistoryRecord


def partition_history(
    records: Sequence[HistoryRecord], seed: int, holdout_fraction: float
) -> tuple[list[HistoryRecord], list[HistoryRecord]]:
    """Split into (training, holdout), disjoint by row_index and deterministic for the seed."""
    if not 0.0 <= holdout_fraction <= 1.0:
        raise ValueError("holdout_fraction must be in [0, 1]")
    row_indices = sorted({r.row_index for r in records})
    order = np.random.default_rng(seed).permutation(len(row_indices))
    n_holdout = round(len(row_indices) * holdout_fraction)
    holdout_rows = {row_indices[i] for i in order[:n_holdout]}
    train = [r for r in records if r.row_index not in holdout_rows]
    holdout = [r for r in records if r.row_index in holdout_rows]
    return train, holdout


def agreement(student_preds: Sequence[str], recorded_preds: Sequence[str]) -> float:
    """Fraction of rows where the student matches the recorded prediction; 0.0 when empty."""
    if len(student_preds) != len(recorded_preds):
        raise ValueError("prediction sequences must have equal length")
    if not recorded_preds:
        return 0.0
    return sum(s == r for s, r in zip(student_preds, recorded_preds)) / len(recorded_preds)


def majority_prediction_agreement(
    train_records: Sequence[HistoryRecord], holdout_records: Sequence[HistoryRecord]
) -> float:
    """Agreement of a constant predictor of the training partition's majority recorded class."""
    if not train_records:
        return 0.0
    counts = Counter(r.predicted_class for r in train_records)
    # Ties break on class name so the result is deterministic.
    majority = max(counts, key=lambda c: (counts[c], c))
    return agreement([majority] * len(holdout_records), [r.predicted_class for r in holdout_records])


def is_eligible(agreement: float, majority_agreement: float) -> bool:
    return agreement > majority_agreement


def gap_recovery(baseline: float, degraded: float, reconstructed: float) -> float | None:
    """(reconstructed - degraded) / (baseline - degraded); None when there is no gap."""
    if baseline <= degraded:
        return None
    return (reconstructed - degraded) / (baseline - degraded)


def meets_recovery_threshold(gap: float | None, threshold: float) -> bool:
    return gap is not None and gap >= threshold
