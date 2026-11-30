"""Transplant_Service: check, evaluate, and conditionally activate a candidate (R11, R12, R16.1)."""
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from dovetail.domain.adapter import Adapter, IncompatibleCandidateError, build_adapter
from dovetail.domain.events import make_event
from dovetail.domain.graph import GraphSpec
from dovetail.domain.metrics import primary_metric
from dovetail.domain.organs import OrganMetadata
from dovetail.domain.run import EventEmitter, GraphRevision
from dovetail.domain.scenario import Scenario
from dovetail.domain.validation import validate_graph
from dovetail.infra.revision_store import RevisionStore
from dovetail.services.registry import ModelRegistry

CANDIDATE_OUTPUT_PORT = "ClassProbabilities"  # what every organ estimator emits


class AdaptedEstimator:
    """Candidate estimator behind an Adapter: takes target-ordered X, returns target-ordered probs.

    Module-level so joblib can pickle it into the registry.
    """

    def __init__(self, estimator: object, adapter: Adapter) -> None:
        self.estimator = estimator
        self.adapter = adapter

    def predict_proba(self, X) -> np.ndarray:
        if isinstance(X, pd.DataFrame):  # iloc keeps the candidate's fitted column names
            X = X.iloc[:, self.adapter.feature_permutation]
        else:
            X = self.adapter.apply_features(X)
        return self.adapter.apply_classes(self.estimator.predict_proba(X))


@dataclass(frozen=True)
class CompatibilityReport:
    compatible: bool
    missing_features: list[str]
    mismatched_classes: list[str]
    port_types_match: bool
    feature_order_differs: bool
    class_order_differs: bool
    adapter: Adapter | None  # None when incompatible


@dataclass(frozen=True)
class TransplantOutcome:
    activated: bool
    score: float
    threshold: float
    revision_id: str | None = None  # the new revision on activation
    organ_id: str | None = None  # the registered adapted organ on activation
    organ_version: int | None = None
    validation_errors: list[str] = field(default_factory=list)


def decide_transplant(score: float, threshold: float) -> bool:
    """Activate when the candidate's score meets the threshold (R12.2, R12.3)."""
    return score >= threshold


class TransplantService:
    def __init__(self, registry: ModelRegistry, revisions: RevisionStore,
                 emit: EventEmitter, activate: Callable[[str], None]) -> None:
        """`activate(revision_id)` makes a revision the Active_Revision (caller owns app state)."""
        self._registry = registry
        self._revisions = revisions
        self._emit = emit
        self._activate = activate

    def check(self, candidate: OrganMetadata, target_node: str,
              revision: GraphRevision) -> CompatibilityReport:
        node = self._target_node(target_node, revision.spec)
        target = self._registry.get_meta(node.organ_id, node.organ_version)
        port_ok = all(p.port_type == CANDIDATE_OUTPUT_PORT for p in node.outputs)
        try:
            adapter = build_adapter(candidate, target)
            missing, mismatched = [], []
        except IncompatibleCandidateError as exc:
            adapter, missing, mismatched = None, exc.missing_features, exc.mismatched_classes
        report = CompatibilityReport(
            compatible=adapter is not None and port_ok,
            missing_features=missing, mismatched_classes=mismatched,
            port_types_match=port_ok,
            feature_order_differs=candidate.feature_schema != target.feature_schema,
            class_order_differs=candidate.class_ordering != target.class_ordering,
            adapter=adapter if port_ok else None,
        )
        self._step("check", revision.revision_id, target_node, {
            "candidate": f"{candidate.organ_id} v{candidate.version}",
            "compatible": report.compatible, "missing_features": missing,
            "mismatched_classes": mismatched, "port_types_match": port_ok,
            "feature_order_differs": report.feature_order_differs,
            "class_order_differs": report.class_order_differs,
        })
        return report

    def evaluate(self, candidate: OrganMetadata, adapter: Adapter, scenario: Scenario) -> float:
        """Primary_Metric of candidate + adapter on the Validation_Split (R12.1)."""
        cfg = scenario.config
        val = scenario.splits["validation"]
        est = AdaptedEstimator(
            self._registry.load_estimator(candidate.organ_id, candidate.version), adapter)
        proba = est.predict_proba(val[list(cfg.feature_columns)])
        labels = np.asarray(adapter.apply_classes(np.asarray(candidate.class_ordering)))
        pred = labels[np.argmax(proba, axis=1)]
        return primary_metric(val[cfg.label_column].astype(str), pred, cfg.primary_metric)

    def transplant(self, candidate: OrganMetadata, target_node: str,
                   degraded_revision: GraphRevision, scenario: Scenario) -> TransplantOutcome:
        rev_id = degraded_revision.revision_id
        report = self.check(candidate, target_node, degraded_revision)
        if report.adapter is None:
            if report.missing_features or report.mismatched_classes:
                raise IncompatibleCandidateError(
                    report.missing_features, report.mismatched_classes)
            raise ValueError(f"Candidate output port type is not {CANDIDATE_OUTPUT_PORT}")
        threshold = scenario.config.transplant_threshold
        score = self.evaluate(candidate, report.adapter, scenario)
        passed = decide_transplant(score, threshold)
        self._step("evaluate", rev_id, target_node,
                   {"score": score, "threshold": threshold, "passed": passed})
        if not passed:
            self._step("activate", rev_id, target_node,
                       {"activated": False, "reason": "below_threshold",
                        "score": score, "threshold": threshold})
            return TransplantOutcome(False, score, threshold)

        node = self._target_node(target_node, degraded_revision.spec)
        target = self._registry.get_meta(node.organ_id, node.organ_version)
        adapted = self._registry.register(
            AdaptedEstimator(
                self._registry.load_estimator(candidate.organ_id, candidate.version),
                report.adapter),
            candidate.model_copy(update={  # the adapted organ speaks the target's schema
                "feature_schema": list(target.feature_schema),
                "class_ordering": list(target.class_ordering)}),
        )
        spec = degraded_revision.spec.model_copy(update={"nodes": [
            n.model_copy(update={"organ_id": adapted.organ_id, "organ_version": adapted.version})
            if n.node_id == target_node else n
            for n in degraded_revision.spec.nodes]})
        result = validate_graph(spec, self._registry.snapshot(), list(scenario.config.feature_columns))
        if not result.accepted:
            errors = [f"{e.code}: {e.detail}" for e in result.errors]
            self._step("activate", rev_id, target_node,
                       {"activated": False, "reason": "validation_failed", "errors": errors,
                        "score": score, "threshold": threshold})
            return TransplantOutcome(False, score, threshold, validation_errors=errors)
        new_id = self._revisions.add(spec)
        self._activate(new_id)
        self._step("activate", new_id, target_node, {
            "activated": True, "previous_revision_id": rev_id, "score": score,
            "threshold": threshold, "organ_id": adapted.organ_id,
            "organ_version": adapted.version})
        return TransplantOutcome(True, score, threshold, new_id, adapted.organ_id, adapted.version)

    @staticmethod
    def _target_node(node_id: str, spec: GraphSpec):
        for n in spec.nodes:
            if n.node_id == node_id and n.kind == "Organ_Node":
                return n
        raise KeyError(f"No Organ_Node {node_id} in revision")

    def _step(self, step: str, revision_id: str, node_id: str, payload: dict) -> None:
        self._emit(make_event("transplant_step", revision_id, None, [node_id],
                              {"step": step, **payload}))
