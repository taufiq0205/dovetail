# Feature: dovetail-mvp, Property 27: All organs failing ends the run with a no-surviving-organ error
"""**Validates: Requirements 9.5**"""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.run import GraphRevision
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.executor import Executor
from dovetail.services.health import NoSurvivingOrganError
from strategies import build_graph

FEATURES = ["f0", "f1", "f2"]
CLASSES = ["a", "b", "c"]


class _Registry:
    def get_meta(self, organ_id, version):
        return SimpleNamespace(feature_schema=FEATURES, class_ordering=CLASSES)

    def load_estimator(self, organ_id, version):
        class _Uniform:
            def predict_proba(self, X):
                return np.full((len(X), len(CLASSES)), 1 / len(CLASSES))
        return _Uniform()


class _Injector:
    def __init__(self, disabled: set[str]) -> None:
        self._d = disabled

    def is_disabled(self, node_id: str) -> bool:
        return node_id in self._d


def _scenario(n: int) -> Scenario:
    cfg = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURES,
        label_column="y", random_seed=0,
        split_proportions={"train": 0.5, "test": 0.5}, primary_metric="accuracy",
        transplant_threshold=0.5, min_history_records=1, recovery_threshold=0.5,
    )
    frame = pd.DataFrame(np.zeros((n, 3)), columns=FEATURES)
    frame["y"] = [CLASSES[i % 3] for i in range(n)]
    return Scenario(config=cfg, splits={"test": frame})


@settings(max_examples=100, deadline=None)
@given(n_organs=st.integers(1, 4), n_rows=st.integers(1, 20))
def test_all_organs_failing_raises_and_fails_output(n_organs, n_rows):
    organ_ids = [f"organ_{i}" for i in range(n_organs)]
    revision = GraphRevision(revision_id="r1", spec=build_graph(n_organs))
    events: list = []
    executor = Executor(_Registry(), injector=_Injector(set(organ_ids)))

    with pytest.raises(NoSurvivingOrganError) as exc:
        executor.run(revision, _scenario(n_rows), "test", "run-1", events.append)

    assert sorted(exc.value.failed_node_ids) == organ_ids
    states = {(e.node_ids[0], e.payload.get("state"))
              for e in events if e.event_type == "node_state"}
    assert ("output", "Failed") in states
