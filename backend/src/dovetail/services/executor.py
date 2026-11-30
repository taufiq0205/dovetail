"""Executor: runs one bound Graph_Revision over a split (R5, R6, R7.1-7.4). Healthy path only."""
import time
import tracemalloc
from datetime import UTC, datetime

import networkx as nx
import numpy as np

from dovetail.domain.combiner import align_to_canonical, combine
from dovetail.domain.graph import GraphSpec, NodeContract
from dovetail.domain.history import HistoryRecord
from dovetail.domain.metrics import mean_confidence, primary_metric
from dovetail.domain.run import (
    EventEmitter, GraphRevision, Prediction, RunEvent, RunResult, VitalSigns,
)
from dovetail.domain.scenario import Scenario
from dovetail.infra.history_store import HistoryStore
from dovetail.services.registry import ModelRegistry


class Executor:
    def __init__(self, registry: ModelRegistry, history_store: HistoryStore | None = None):
        self._registry = registry
        self._history = history_store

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

        def send(kind: str, node_ids: list[str], payload: dict) -> None:
            emit(RunEvent(
                event_type=kind, revision_id=revision.revision_id, run_id=run_id,
                node_ids=node_ids, timestamp=datetime.now(UTC).isoformat(), payload=payload,
            ))

        started_tracing = not tracemalloc.is_tracing()
        if started_tracing:
            tracemalloc.start()
        else:
            tracemalloc.reset_peak()
        t_run = time.perf_counter()
        send("run_started", [], {"split": split})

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
            ins = [out[u] for u in upstream[nid]]
            if node.kind == "Data_Source":
                out[nid] = {"frame": frame}
            elif node.kind == "Preprocessor":
                out[nid] = {"frame": ins[0]["frame"][list(cfg.feature_columns)]}
            elif node.kind == "Organ_Node":
                out[nid] = self._run_organ(node, ins[0]["frame"], revision, run_id,
                                          history if split == "history" else None)
            elif node.kind == "Combiner":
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
            send("node_state", [nid], {"state": "Healthy"})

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
            executed_node_ids=executed, degraded=False, failed_node_ids=[],
        )
        send("run_completed", [], {"completed_predictions": len(predictions)})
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
