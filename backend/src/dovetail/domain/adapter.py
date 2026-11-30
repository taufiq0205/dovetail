"""Transplant adapter: reorders features and class probabilities (R11.2-11.5)."""

from dataclasses import dataclass

import numpy as np

from dovetail.domain.organs import OrganMetadata


class IncompatibleCandidateError(Exception):
    """Candidate's feature or class *sets* differ from the target's (R11.3)."""

    def __init__(
        self, missing_features: list[str], mismatched_classes: list[str]
    ) -> None:
        super().__init__(
            f"Incompatible candidate: missing features {missing_features}, "
            f"mismatched classes {mismatched_classes}"
        )
        self.missing_features = missing_features
        self.mismatched_classes = mismatched_classes


def _invert(perm: list[int]) -> list[int]:
    return np.argsort(perm).tolist()


@dataclass(frozen=True)
class Adapter:
    """Sits in front of a candidate whose orderings differ from the target's.

    feature_permutation[j]: column of target-ordered X that the candidate expects
        at position j.
    class_permutation[i]: column of the candidate's probabilities holding the
        target's class i.
    """

    feature_permutation: list[int]
    class_permutation: list[int]

    def apply_features(self, X: np.ndarray) -> np.ndarray:
        """Target-ordered feature matrix -> candidate-ordered."""
        return np.asarray(X)[..., self.feature_permutation]

    def apply_classes(self, probs: np.ndarray) -> np.ndarray:
        """Candidate-ordered probabilities -> target Class_Ordering."""
        return np.asarray(probs)[..., self.class_permutation]

    def inverse(self) -> "Adapter":
        return Adapter(
            _invert(self.feature_permutation), _invert(self.class_permutation)
        )


def build_adapter(candidate: OrganMetadata, target: OrganMetadata) -> Adapter:
    """Raises IncompatibleCandidateError when the sets (not just order) differ."""
    cand_features, tgt_features = candidate.feature_schema, target.feature_schema
    cand_classes, tgt_classes = candidate.class_ordering, target.class_ordering
    # Extra candidate features are also unfulfillable by the target's data.
    missing = [f for f in tgt_features if f not in cand_features] + [
        f for f in cand_features if f not in tgt_features
    ]
    mismatched = [c for c in tgt_classes if c not in cand_classes] + [
        c for c in cand_classes if c not in tgt_classes
    ]
    if missing or mismatched:
        raise IncompatibleCandidateError(missing, mismatched)
    return Adapter(
        feature_permutation=[tgt_features.index(f) for f in cand_features],
        class_permutation=[cand_classes.index(c) for c in tgt_classes],
    )
