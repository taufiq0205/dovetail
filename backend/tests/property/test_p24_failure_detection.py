# Feature: dovetail-mvp, Property 24: Failure detection sets Failed and emits a Health_Event
"""Validates: Requirements 8.1, 9.1"""
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st
from sklearn.dummy import DummyClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from strategies import build_graph  # noqa: E402

from dovetail.domain.organs import OrganMetadata  # noqa: E402
from dovetail.domain.run import GraphRevision  # noqa: E402
from dovetail.domain.scenario import Scenario, ScenarioConfig  # noqa: E402
from dovetail.services.executor import Executor  # noqa: E402
from dovetail.services.failure_injector import FailureInjector  # noqa: E402
from dovetail.services.registry import ModelRegistry  # noqa: E402

FEATURES = ["f0", "f1", "f2"]
CLASSES = ["0", "1"]


class RaisingEstimator(DummyClassifier):
    def predict_proba(self, X):
        raise RuntimeError("boom")


def _scenario() -> Scenario:
    X = pd.DataFrame(np.random.default_rng(0).normal(size=(10, 3)), columns=FEATURES)
    cfg = ScenarioConfig(
        dataset_id="t", dataset_file="t.csv", feature_columns=FEATURES, label_column="y",
        random_seed=0, split_proportions={"train": 0.5, "validation": 0.1, "test": 0.2,
                                          "history": 0.2},
        primary_metric="accuracy", transplant_threshold=0.0, min_history_records=1,
        recovery_threshold=0.0,
    )
    return Scenario(config=cfg, splits={"test": X.assign(y=[0, 1] * 5)})


@settings(max_examples=100, deadline=None)
@given(n=st.integers(2, 4), data=st.data(),
       cause=st.sampled_from(["disabled", "error", "artifact_unavailable"]))
def test_failure_detection_sets_failed_and_emits_health_event(n, data, cause):
    failing = f"organ_{data.draw(st.integers(0, n - 1))}"
    with tempfile.TemporaryDirectory() as tmp:
        registry = ModelRegistry(Path(tmp))
        for i in range(n):
            est_cls = RaisingEstimator if (cause == "error" and f"organ_{i}" == failing) \
                else DummyClassifier
            est = est_cls(strategy="prior").fit(np.zeros((2, 3)), [0, 1])
            stored = registry.register(est, OrganMetadata(
                organ_id=f"organ_{i}", version=1, model_family="dummy",
                feature_schema=FEATURES, class_ordering=CLASSES,
                artifact_location="", availability="available"))
            assert stored.version == 1
        events: list = []
        injector = FailureInjector(Path(tmp), registry, events.append, lambda: "rev-1")
        if cause == "disabled":
            injector.disable_node(failing, failing)
        elif cause == "artifact_unavailable":
            injector.make_artifact_unavailable(failing, 1, failing)
        events.clear()  # drop injection events; only the run's events matter

        result = Executor(registry, injector=injector).run(
            GraphRevision(revision_id="rev-1", spec=build_graph(n)),
            _scenario(), "test", "run-1", events.append)

        assert result.failed_node_ids == [failing]
        states = [e.payload["state"] for e in events
                  if e.event_type == "node_state" and e.node_ids == [failing]]
        assert states[-1] == "Failed"
        health = [e for e in events if e.event_type == "health"
                  and e.payload.get("node_id") == failing]
        assert len(health) == 1
        assert health[0].node_ids == [failing]
        assert health[0].payload["organ_id"] == failing
        assert health[0].payload["run_id"] == "run-1"
        reason = health[0].payload["reason"]
        assert reason.startswith("error") if cause == "error" else reason == cause
