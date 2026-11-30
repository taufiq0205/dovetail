# Feature: dovetail-mvp, Property 19: Execution is deterministic
"""**Validates: Requirements 5.6**"""
from types import SimpleNamespace

import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.run import GraphRevision
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.executor import Executor
from strategies import build_graph

FEATURES = ["f0", "f1", "f2"]
CLASSES = ["a", "b", "c"]


class _LinearSoftmax:
    """Fixed-weight estimator; weights derive only from the seed."""

    def __init__(self, seed: int) -> None:
        self.w = np.random.default_rng(seed).normal(size=(len(FEATURES), len(CLASSES)))

    def predict_proba(self, X):
        z = np.asarray(X, dtype=float) @ self.w
        e = np.exp(z - z.max(axis=1, keepdims=True))
        return e / e.sum(axis=1, keepdims=True)


class _Registry:
    def get_meta(self, organ_id, version):
        return SimpleNamespace(feature_schema=FEATURES, class_ordering=CLASSES)

    def load_estimator(self, organ_id, version):
        return _LinearSoftmax(int(organ_id.split("_")[1]) * 10 + version)


def _scenario(rows: np.ndarray, labels: list[str]) -> Scenario:
    cfg = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURES,
        label_column="y", random_seed=0,
        split_proportions={"train": 0.5, "test": 0.5}, primary_metric="accuracy",
        transplant_threshold=0.5, min_history_records=1, recovery_threshold=0.5,
    )
    frame = pd.DataFrame(rows, columns=FEATURES)
    frame["y"] = labels
    return Scenario(config=cfg, splits={"test": frame})


@st.composite
def runs(draw):
    n = draw(st.integers(1, 20))
    rows = np.array(draw(st.lists(
        st.lists(st.floats(-5, 5, allow_nan=False), min_size=3, max_size=3),
        min_size=n, max_size=n)))
    labels = draw(st.lists(st.sampled_from(CLASSES), min_size=n, max_size=n))
    return draw(st.integers(1, 4)), rows, labels


@settings(max_examples=100, deadline=None)
@given(run=runs())
def test_two_runs_give_identical_predictions(run):
    n_organs, rows, labels = run
    revision = GraphRevision(revision_id="r1", spec=build_graph(n_organs))
    scenario = _scenario(rows, labels)
    first = Executor(_Registry()).run(revision, scenario, "test", "run-1", lambda e: None)
    second = Executor(_Registry()).run(revision, scenario, "test", "run-2", lambda e: None)
    assert first.predictions == second.predictions
    assert first.vital_signs.primary_metric == second.vital_signs.primary_metric
    assert first.executed_node_ids == second.executed_node_ids
