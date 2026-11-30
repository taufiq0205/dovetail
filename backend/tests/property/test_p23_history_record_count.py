# Feature: dovetail-mvp, Property 23: History record-count invariant
"""**Validates: Requirements 7.4**"""
from types import SimpleNamespace

import numpy as np
import pandas as pd
from hypothesis import given, settings, strategies as st

from dovetail.domain.graph import EdgeSpec, GraphSpec, NodeContract, Port
from dovetail.domain.run import GraphRevision
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.infra.history_store import HistoryStore
from dovetail.services.executor import Executor

FEATURES = ["f0", "f1"]
CLASSES = ["0", "1"]


class _Est:
    def predict_proba(self, X):
        p = 1 / (1 + np.exp(-X.iloc[:, 0].to_numpy(dtype=float)))
        return np.column_stack([1 - p, p])


class _Registry:
    def get_meta(self, organ_id, version):
        return SimpleNamespace(feature_schema=FEATURES, class_ordering=CLASSES)

    def load_estimator(self, organ_id, version):
        return _Est()


def _node(nid, kind, **kw):
    return NodeContract(node_id=nid, kind=kind, inputs=[], outputs=[Port(name="o", port_type="TabularFrame")], **kw)


def _revision(n_organs):
    nodes = [_node("src", "Data_Source"), _node("comb", "Combiner"), _node("out", "Output")]
    edges = [EdgeSpec(edge_id="e_c_o", source_node="comb", source_port="o", target_node="out", target_port="i")]
    for i in range(n_organs):
        nodes.append(_node(f"organ{i}", "Organ_Node", organ_id=f"o{i}", organ_version=1))
        edges.append(EdgeSpec(edge_id=f"e_s_{i}", source_node="src", source_port="o",
                              target_node=f"organ{i}", target_port="i"))
        edges.append(EdgeSpec(edge_id=f"e_{i}_c", source_node=f"organ{i}", source_port="o",
                              target_node="comb", target_port="i"))
    return GraphRevision(revision_id="r1", spec=GraphSpec(nodes=nodes, edges=edges))


def _scenario(hist_rows, test_rows):
    cfg = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURES, label_column="y",
        random_seed=0, split_proportions={"train": 0.25, "validation": 0.25, "test": 0.25, "history": 0.25},
        primary_metric="accuracy", transplant_threshold=0.0, min_history_records=1, recovery_threshold=0.0,
    )

    def frame(n, start):
        return pd.DataFrame(
            {"f0": np.linspace(-1, 1, n), "f1": np.arange(n, dtype=float),
             "y": [CLASSES[i % 2] for i in range(n)]},
            index=range(start, start + n),
        )

    return Scenario(config=cfg, splits={"history": frame(hist_rows, 100), "test": frame(test_rows, 500)})


@settings(max_examples=100, deadline=None)
@given(n_organs=st.integers(1, 3), hist_rows=st.integers(1, 12), test_rows=st.integers(1, 12))
def test_history_record_count(n_organs, hist_rows, test_rows):
    scenario, rev = _scenario(hist_rows, test_rows), _revision(n_organs)
    store = HistoryStore(":memory:")
    try:
        ex = Executor(_Registry(), store)
        ex.run(rev, scenario, "test", "run_test", lambda e: None)
        assert store.read_for_run("run_test") == []  # non-history split writes none

        ex.run(rev, scenario, "history", "run_hist", lambda e: None)
        recs = store.read_for_run("run_hist")
        assert len(recs) == n_organs * hist_rows
        expected_rows = sorted(scenario.splits["history"].index)
        for i in range(n_organs):
            node_rows = sorted(r.row_index for r in recs if r.node_id == f"organ{i}")
            assert node_rows == expected_rows  # exactly one record per history row
    finally:
        store.close()
