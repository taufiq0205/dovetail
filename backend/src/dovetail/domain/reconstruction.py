"""Pure reconstruction rules: history partition, agreement, eligibility, gap recovery (R13, R14)."""
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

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


@dataclass(frozen=True)
class ExampleRow:
    """One holdout row; both vectors are already in the failed organ's class order."""
    row_index: int
    recorded_class: str
    original_proba: Sequence[float]
    student_proba: Sequence[float]


def align_proba(proba: Sequence[float], record_order: Sequence[str], class_order: Sequence[str]) -> list[float]:
    """Reorder a record's vector from its own class_ordering into class_order."""
    by_class = dict(zip(record_order, proba))
    if len(by_class) != len(proba) or set(by_class) != set(class_order):
        raise ValueError("record class_ordering does not match the failed organ's classes")
    return [float(by_class[c]) for c in class_order]


EXAMPLE_RULES = ("confident_agreement", "uncertain", "disagreement")



def select_examples(rows: Sequence[ExampleRow], class_order: Sequence[str]) -> tuple[list[dict], list[str]]:
    """Pick up to one row per rule, in order, skipping earlier picks. Returns (examples, missing_rules)."""
    info = {}
    for r in rows:
        orig, stu = np.asarray(r.original_proba, float), np.asarray(r.student_proba, float)
        # np.argmax returns the first maximum, i.e. the first class in class_order.
        info[r.row_index] = (r, class_order[int(np.argmax(stu))], float(orig.max()), 0.5 * float(np.abs(orig - stu).sum()))
    # (candidate filter, score to maximize); uncertain negates the top probability to minimize it.
    rules = {
        "confident_agreement": (lambda r, s, top, d: s == r.recorded_class, lambda r, s, top, d: top),
        "uncertain": (lambda r, s, top, d: True, lambda r, s, top, d: -top),
        "disagreement": (lambda r, s, top, d: s != r.recorded_class, lambda r, s, top, d: d),
    }
    picked: set[int] = set()
    examples, missing = [], []
    for name in EXAMPLE_RULES:
        keep, score = rules[name]
        cands = [i for i, v in info.items() if i not in picked and keep(*v)]
        if not cands:
            missing.append(name)
            continue
        best = min(cands, key=lambda i: (-score(*info[i]), i))
        picked.add(best)
        r, s, _, _ = info[best]
        examples.append({
            "rule": name, "row_index": best, "recorded_class": r.recorded_class, "student_class": s,
            "original_proba": [float(x) for x in r.original_proba],
            "student_proba": [float(x) for x in r.student_proba],
        })
    return examples, missing
