"""Executor: runs one bound Graph_Revision over a split (R5, R6, R7.1-7.4). Healthy path only."""
import time
import tracemalloc

import networkx as nx
import numpy as np

from dovetail.domain.combiner import align_to_canonical, combine
from dovetail.domain.graph import GraphSpec, NodeContract
from dovetail.domain.history import HistoryRecord
from dovetail.domain.metrics import mean_confidence, primary_metric
from dovetail.domain.run import (
    EventEmitter, GraphRevision, Prediction, RunResult, VitalSigns,
)
from dovetail.domain.events import EventType, RunEvent, make_event
from dovetail.domain.scenario import Scenario
from dovetail.infra.history_store import HistoryStore
from dovetail.domain.organs import ArtifactUnavailableError
from dovetail.services.failure_injector import FailureInjector
from dovetail.services.health import AdaptiveController, HealthMonitor, NoSurvivingOrganError
from dovetail.services.registry import ModelRegistry


def output_id(nodes: dict[str, NodeContract]) -> str:
    return next(n for n, c in sorted(nodes.items()) if c.kind == "Output")


class Executor:
    def __init__(self, registry: ModelRegistry, history_store: HistoryStore | None = None,
                 injector: FailureInjector | None = None):
        self._registry = registry
        self._history = history_store
        self._injector = injector

    def run(
        self, revision: GraphRevision, scenario: Scenario, split: str,
        run_id: str, emit: EventEmitter,
    ) -> RunResult:
        spec: GraphSpec = revision.spec  # bound for the whole run (R5.2, R5.3)
        cfg = scenario.config
        frame = scenario.splits[split]
        nodes = {n.node_id: n for n in spec.nodes}
        graph = nx.DiGraph()
        graph.add_nodes_from(sorted(nodes))
        graph.add_edges_from((e.source_node, e.target_node) for e in spec.edges)
        order = list(nx.lexicographical_topological_sort(graph))  # deterministic order
        upstream = {
            nid: [e.source_node for e in sorted(spec.edges, key=lambda e: e.edge_id)
                  if e.target_node == nid]
            for nid in nodes
        }

        def send(kind: EventType, node_ids: list[str], payload: dict) -> RunEvent:
            event = make_event(kind, revision.revision_id, run_id, node_ids, payload)
            emit(event)
            return event

        started_tracing = not tracemalloc.is_tracing()
        if started_tracing:
            tracemalloc.start()
        else:
            tracemalloc.reset_peak()
        t_run = time.perf_counter()
        send("run_started", [], {"split": split})
        controller = AdaptiveController()
        monitor = HealthMonitor(controller, emit, revision.revision_id, run_id)

        out: dict[str, dict] = {}  # node_id -> produced values
        latency: dict[str, float] = {}
        executed: list[str] = []
        history: list[HistoryRecord] = []
        predictions: list[Prediction] = []
        confidences: np.ndarray | None = None
        labels_pred: np.ndarray | None = None

        for nid in order:
            node = nodes[nid]
            send("node_state", [nid], {"state": "Running"})
            t0 = time.perf_counter()
            # Failed organs are absent from `out`; the controller drops them (R9.2).
            ins = [out[u] for u in controller.surviving(upstream[nid])]
            if node.kind == "Data_Source":
                out[nid] = {"frame": frame}
            elif node.kind == "Preprocessor":
                out[nid] = {"frame": ins[0]["frame"][list(cfg.feature_columns)]}
            elif node.kind == "Organ_Node":
                reason = None
                if self._injector is not None and self._injector.is_disabled(nid):
                    reason = "disabled"
                else:
                    try:
                        out[nid] = self._run_organ(node, ins[0]["frame"], revision, run_id,
                                                  history if split == "history" else None)
                    except ArtifactUnavailableError:
                        reason = "artifact_unavailable"
                    except Exception as exc:  # organ faults must not crash the run (R9.1)
                        reason = f"error: {exc}"
                if reason is not None:
                    monitor.report_failure(nid, node.organ_id, reason)
                    continue
            elif node.kind == "Combiner":
                if not ins:
                    send("node_state", [nid], {"state": "Failed"})
                    send("node_state", [output_id(nodes)], {"state": "Failed"})
                    failed = controller.failed_node_ids
                    send("run_completed", [], {"error": "no_surviving_organ",
                                               "failed_node_ids": failed})
                    if started_tracing:
                        tracemalloc.stop()
                    raise NoSurvivingOrganError(failed)
                if controller.degraded:
                    send("health", [], {
                        "kind": "fallback", "failed_node_ids": controller.failed_node_ids,
                        "surviving_node_ids": controller.surviving(upstream[nid]),
                    })
                canonical = sorted(ins[0]["classes"])
                aligned = [align_to_canonical(i["proba"], i["classes"], canonical) for i in ins]
                proba, pred = combine(aligned, canonical)
                out[nid] = {"proba": proba, "pred": pred, "classes": canonical}
            elif node.kind == "Output":
                src = ins[0]
                labels_pred = np.asarray(src["pred"]).astype(str)
                confidences = np.asarray(src["proba"]).max(axis=1) if "proba" in src else None
                for i, idx in enumerate(frame.index):
                    predictions.append(Prediction(
                        row_index=int(idx), predicted_class=str(labels_pred[i]),
                        confidence=None if confidences is None else float(confidences[i]),
                    ))
                out[nid] = {}
            latency[nid] = (time.perf_counter() - t0) * 1000
            executed.append(nid)
            degraded_here = controller.degraded and node.kind in ("Combiner", "Output")
            send("node_state", [nid], {"state": "Degraded" if degraded_here else "Healthy"})

        peak = tracemalloc.get_traced_memory()[1]
        if started_tracing:
            tracemalloc.stop()

        metric = None
        if cfg.label_column in frame.columns and labels_pred is not None:
            y_true = frame[cfg.label_column].astype(str).to_numpy()
            metric = primary_metric(y_true, labels_pred, cfg.primary_metric)
        if split == "history" and self._history is not None and history:  # R7.1
            self._history.append_many(history)

        total_ms = (time.perf_counter() - t_run) * 1000
        result = RunResult(
            run_id=run_id, revision_id=revision.revision_id, split=split,
            predictions=predictions,
            vital_signs=VitalSigns(
                primary_metric=metric,
                mean_confidence=0.0 if confidences is None else mean_confidence(
                    confidences.reshape(-1, 1)),
                total_latency_ms=total_ms, per_node_latency_ms=latency,
                completed_predictions=len(predictions), peak_memory_bytes=int(peak),
            ),
            executed_node_ids=executed, degraded=controller.degraded,
            failed_node_ids=controller.failed_node_ids,
        )
        result.completed_at = send(
            "run_completed", [], {"completed_predictions": len(predictions)}).timestamp
        return result

    def _run_organ(self, node: NodeContract, frame, revision: GraphRevision,
                   run_id: str, history: list[HistoryRecord] | None) -> dict:
        assert node.organ_id is not None and node.organ_version is not None
        meta = self._registry.get_meta(node.organ_id, node.organ_version)
        est = self._registry.load_estimator(node.organ_id, node.organ_version)
        X = frame[list(meta.feature_schema)]  # Feature_Schema columns, in order
        proba = np.asarray(est.predict_proba(X), dtype=float)
        classes = list(meta.class_ordering)
        pred = np.asarray(classes)[np.argmax(proba, axis=1)]
        for i, idx in enumerate(X.index if history is not None else ()):
            history.append(HistoryRecord(
                run_id=run_id, revision_id=revision.revision_id, node_id=node.node_id,
                organ_id=node.organ_id, organ_version=node.organ_version,
                row_index=int(idx),
                inputs={c: float(v) for c, v in zip(X.columns, X.iloc[i].to_numpy())},
                predicted_class=str(pred[i]), proba=proba[i].tolist(),
                class_ordering=classes,
            ))
        return {"proba": proba, "pred": pred, "classes": classes}
