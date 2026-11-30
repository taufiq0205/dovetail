# Feature: dovetail-mvp, Property 16: Execution respects topological order
"""**Validates: Requirements 5.1**"""
from types import SimpleNamespace

import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.run import GraphRevision
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.executor import Executor
from tests.fakes import CLASS_ORDERING, FEATURE_SCHEMA
from tests.strategies import graph_specs


class _FakeEstimator:
    def predict_proba(self, X):
        p = np.tile([0.3, 0.7], (len(X), 1))
        return p


class _FakeRegistry:
    def get_meta(self, organ_id, version):
        return SimpleNamespace(feature_schema=FEATURE_SCHEMA, class_ordering=CLASS_ORDERING)

    def load_estimator(self, organ_id, version):
        return _FakeEstimator()


def _scenario() -> Scenario:
    cfg = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURE_SCHEMA,
        label_column="y", random_seed=0,
        split_proportions={"train": 0.25, "validation": 0.25, "test": 0.25, "history": 0.25},
        primary_metric="accuracy", transplant_threshold=0.0,
        min_history_records=1, recovery_threshold=0.0,
    )
    df = pd.DataFrame({c: [0.1, 0.2, 0.3] for c in FEATURE_SCHEMA})
    df["y"] = ["0", "1", "0"]
    return Scenario(config=cfg, splits={"test": df})


@settings(max_examples=100)
@given(st.data())
def test_running_follows_topological_order(data):
    spec = data.draw(graph_specs())
    # Shuffle declaration order so the order cannot come from list position.
    nodes = data.draw(st.permutations(spec.nodes))
    edges = data.draw(st.permutations(spec.edges))
    spec = spec.model_copy(update={"nodes": list(nodes), "edges": list(edges)})

    events = []
    Executor(_FakeRegistry()).run(
        GraphRevision(revision_id="r1", spec=spec), _scenario(), "test", "run1", events.append
    )

    log = [(e.node_ids[0], e.payload["state"]) for e in events if e.event_type == "node_state"]
    pos = {entry: i for i, entry in enumerate(log)}
    assert {n.node_id for n in spec.nodes} == {nid for nid, s in log if s == "Running"}
    for e in spec.edges:
        assert pos[(e.source_node, "Healthy")] < pos[(e.target_node, "Running")]
