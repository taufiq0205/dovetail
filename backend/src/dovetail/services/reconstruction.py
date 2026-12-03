"""Reconstruction_Trainer: distill a failed organ's recorded behavior into a student (R13, R14, R16.1)."""
from dataclasses import dataclass, replace
from typing import Protocol
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from dovetail.domain.events import make_event
from dovetail.domain.history import HistoryRecord
from dovetail.domain.organs import OrganMetadata
from dovetail.domain.reconstruction import (
    agreement, is_eligible, majority_prediction_agreement, partition_history)
from dovetail.domain.run import EventEmitter
from dovetail.domain.scenario import Scenario
from dovetail.services.registry import ModelRegistry

HOLDOUT_FRACTION = 0.2


class HistoryReader(Protocol):
    def read_for_organ(self, organ_id: str, version: int) -> list[HistoryRecord]: ...


class ReconstructionPreconditionError(Exception):
    """The failed organ is still available, or its history is too small (R13.2, R13.8)."""

    def __init__(self, reason: str, available: int | None = None,
                 required: int | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.available = available
        self.required = required


class StudentEstimator:
    """Forest whose predict_proba columns follow the failed organ's Class_Ordering.
    Module-level so joblib can pickle it into the registry.
    """

    def __init__(self, forest: RandomForestClassifier, class_ordering: list[str]) -> None:
        self.forest = forest
        self.class_ordering = list(class_ordering)

    def predict_proba(self, X) -> np.ndarray:
        raw = self.forest.predict_proba(X)
        out = np.zeros((raw.shape[0], len(self.class_ordering)))
        for j, c in enumerate(self.forest.classes_):  # hard-label fits may miss classes
            out[:, self.class_ordering.index(str(c))] = raw[:, j]
        return out


@dataclass(frozen=True)
class ReconstructionOutcome:
    eligible: bool
    agreement: float
    majority_agreement: float
    organ_id: str  # the registered student
    organ_version: int
    train_records: int
    holdout_records: int
    distillation: str  # "soft" | "hard"


def build_training_set(
    records: list[HistoryRecord], feature_schema: list[str], class_ordering: list[str],
) -> tuple[pd.DataFrame, list[str], np.ndarray | None, str]:
    """(X, y, sample_weight, mode). Targets come only from recorded outputs (R13.5-13.7)."""
    if records and all(r.proba is not None for r in records):
        rows, labels, weights = [], [], []
        for r in records:
            order = r.class_ordering or class_ordering
            row = [r.inputs[f] for f in feature_schema]
            for cls, p in zip(order, r.proba):
                rows.append(row)
                labels.append(cls)
                weights.append(p)
        return (pd.DataFrame(rows, columns=feature_schema), labels,
                np.asarray(weights, dtype=float), "soft")
    X = pd.DataFrame([[r.inputs[f] for f in feature_schema] for r in records],
                     columns=feature_schema)
    return X, [r.predicted_class for r in records], None, "hard"


class ReconstructionTrainer:
    def __init__(self, registry: ModelRegistry, history: HistoryReader, emit: EventEmitter,
                 holdout_fraction: float = HOLDOUT_FRACTION, revision_id: str = "") -> None:
        self._registry = registry
        self._history = history
        self._emit = emit
        self._holdout_fraction = holdout_fraction
        self._revision_id = revision_id  # stamped on every Run_Event (R16.1)

    def reconstruct(self, failed_organ_id: str, failed_version: int,
                    scenario: Scenario,
                    hard_labels: bool = False) -> ReconstructionOutcome:
        cfg = scenario.config
        failed = self._registry.get_meta(failed_organ_id, failed_version)
        if failed.availability != "unavailable":
            self._fail("organ_available", failed, {})
            raise ReconstructionPreconditionError(
                f"{failed_organ_id} v{failed_version} is still available")
        records = self._history.read_for_organ(failed_organ_id, failed_version)
        required = cfg.min_history_records
        if len(records) < required:
            self._fail("insufficient_history", failed,
                       {"available": len(records), "required": required})
            raise ReconstructionPreconditionError(
                f"Insufficient history: {len(records)} available, {required} required",
                len(records), required)
        self._step("preconditions", failed, {"available": len(records), "required": required})

        train, holdout = partition_history(records, cfg.random_seed, self._holdout_fraction)
        self._step("partition", failed, {"train": len(train), "holdout": len(holdout)})

        if hard_labels:  # drop probabilities so build_training_set takes its hard-label branch
            train = [replace(r, proba=None) for r in train]
        X, y, weight, mode = build_training_set(
            train, failed.feature_schema, failed.class_ordering)
        forest = RandomForestClassifier(random_state=cfg.random_seed, n_jobs=1)  # n_jobs>1 reorders float sums, breaking replay equality
        forest.fit(X, y, sample_weight=weight)
        student = StudentEstimator(forest, failed.class_ordering)
        self._step("train", failed, {"distillation": mode, "examples": len(y)})

        hx = pd.DataFrame([[r.inputs[f] for f in failed.feature_schema] for r in holdout],
                          columns=failed.feature_schema)
        labels = np.asarray(failed.class_ordering)
        preds = labels[np.argmax(student.predict_proba(hx), axis=1)].tolist() if len(holdout) else []
        recorded = [r.predicted_class for r in holdout]
        agree = agreement(preds, recorded)
        majority = majority_prediction_agreement(train, holdout)
        eligible = is_eligible(agree, majority)

        meta = self._registry.register(student, OrganMetadata(
            organ_id=f"student-{failed_organ_id}", version=0, model_family="student",
            feature_schema=list(failed.feature_schema),
            class_ordering=list(failed.class_ordering),
            artifact_location="", availability="available"))
        self._step("evaluate", failed, {
            "eligible": eligible, "agreement": agree, "majority_agreement": majority,
            "student": f"{meta.organ_id} v{meta.version}"})
        return ReconstructionOutcome(eligible, agree, majority, meta.organ_id, meta.version,
                                     len(train), len(holdout), mode)

    def _fail(self, reason: str, failed: OrganMetadata, extra: dict) -> None:
        self._step("rejected_precondition", failed, {"reason": reason, **extra})

    def _step(self, step: str, failed: OrganMetadata, payload: dict) -> None:
        self._emit(make_event("reconstruction_step", self._revision_id, None, [],
                              {"step": step, "organ_id": failed.organ_id,
                               "organ_version": failed.version, **payload}))
