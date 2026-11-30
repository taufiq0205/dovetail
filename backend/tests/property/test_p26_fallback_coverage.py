# Feature: dovetail-mvp, Property 26: Fallback uses only surviving organs and still covers every row
"""**Validates: Requirements 9.2, 9.4**"""
from types import SimpleNamespace

import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.run import GraphRevision
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.executor import Executor
from strategies import build_graph

FEATURES = ["f0", "f1"]
CLASSES = ["a", "b", "c"]


class _Estimator:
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
        return _Estimator(int(organ_id.split("_")[1]) + 1)


class _Injector:
    def __init__(self, disabled: set[str]) -> None:
        self._d = disabled

    def is_disabled(self, node_id: str) -> bool:
        return node_id in self._d


@st.composite
def cases(draw):
    n_organs = draw(st.integers(2, 4))
    failed = draw(st.sets(st.integers(0, n_organs - 1), min_size=1, max_size=n_organs - 1))
    n_rows = draw(st.integers(1, 15))
    rows = np.array(draw(st.lists(
        st.lists(st.floats(-5, 5, allow_nan=False), min_size=2, max_size=2),
        min_size=n_rows, max_size=n_rows)))
    return n_organs, failed, rows


@settings(max_examples=100, deadline=None)
@given(case=cases())
def test_fallback_averages_survivors_and_covers_every_row(case):
    n_organs, failed, rows = case
    cfg = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURES,
        label_column="y", random_seed=0,
        split_proportions={"train": 0.5, "test": 0.5}, primary_metric="accuracy",
        transplant_threshold=0.5, min_history_records=1, recovery_threshold=0.5,
    )
    frame = pd.DataFrame(rows, columns=FEATURES)
    frame["y"] = "a"
    scenario = Scenario(config=cfg, splits={"test": frame})
    disabled = {f"organ_{i}" for i in failed}

    result = Executor(_Registry(), injector=_Injector(disabled)).run(
        GraphRevision(revision_id="r1", spec=build_graph(n_organs)),
        scenario, "test", "run-1", lambda e: None)

    assert result.degraded
    assert sorted(result.failed_node_ids) == sorted(disabled)
    assert [p.row_index for p in result.predictions] == list(range(len(rows)))

    survivors = [i for i in range(n_organs) if i not in failed]
    mean = np.mean([_Estimator(i + 1).predict_proba(rows) for i in survivors], axis=0)
    assert [p.predicted_class for p in result.predictions] == [
        CLASSES[k] for k in np.argmax(mean, axis=1)]
    np.testing.assert_allclose(
        [p.confidence for p in result.predictions], mean.max(axis=1), atol=1e-9)
