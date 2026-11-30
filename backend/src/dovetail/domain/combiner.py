"""Combiner rule: average class-probability matrices aligned to a canonical class order."""
from collections.abc import Sequence

import numpy as np


def align_to_canonical(
    probs: np.ndarray, class_ordering: Sequence[str], canonical_classes: Sequence[str]
) -> np.ndarray:
    """Reorder columns of `probs` (n_rows, n_classes) from `class_ordering` to `canonical_classes`."""
    if sorted(class_ordering) != sorted(canonical_classes):
        raise ValueError("class_ordering and canonical_classes must hold the same classes")
    index = {c: i for i, c in enumerate(class_ordering)}
    return np.asarray(probs)[:, [index[c] for c in canonical_classes]]


def combine(
    prob_vectors: Sequence[np.ndarray], canonical_classes: Sequence[str]
) -> tuple[np.ndarray, np.ndarray]:
    """Return (elementwise mean probabilities, argmax class label per row).

    Every matrix must already be aligned to `canonical_classes`.
    """
    if len(prob_vectors) == 0:
        raise ValueError("combine requires at least one probability vector")
    mean = np.mean(np.stack([np.asarray(p, dtype=float) for p in prob_vectors]), axis=0)
    if mean.shape[-1] != len(canonical_classes):
        raise ValueError("probability width does not match canonical_classes")
    return mean, np.asarray(canonical_classes)[np.argmax(mean, axis=-1)]
