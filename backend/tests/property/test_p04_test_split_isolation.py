# Feature: dovetail-mvp, Property 4: Test split is isolated from training and student history
"""**Validates: Requirements 1.6**"""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from dovetail.domain.adapter import build_adapter
from dovetail.domain.graph import parse_graph_spec
from dovetail.domain.run import GraphRevision
from dovetail.domain.scenario import Scenario, ScenarioConfig, partition_rows
from dovetail.infra.history_store import HistoryStore
from dovetail.services import reconstruction, trainer, transplant
from dovetail.services.executor import Executor
from dovetail.services.reconstruction import ReconstructionTrainer
from dovetail.services.registry import ModelRegistry
from dovetail.services.trainer import Trainer
from dovetail.services.transplant import TransplantService

sys.path.insert(0, str(Path(__file__).parents[1]))
from test_api_app import _three_organ_graph  # noqa: E402

FEATURES = ["f0", "f1", "f2"]
CLASSES = ["a", "b", "c"]


def _scenario(n_rows: int, seed: int, props: dict[str, float]) -> Scenario:
    rng = np.random.default_rng(seed)
    y = np.arange(n_rows) % 3  # every class lands in every sizeable split
    df = pd.DataFrame(rng.normal(size=(n_rows, 3)) + y[:, None], columns=FEATURES)
    df["label"] = [CLASSES[i] for i in y]
    cfg = ScenarioConfig(
        dataset_id="p04", dataset_file="p04.csv", feature_columns=FEATURES,
        label_column="label", random_seed=seed, split_proportions=props,
        primary_metric="accuracy", transplant_threshold=0.0, min_history_records=5,
        recovery_threshold=0.5)
    parts = partition_rows(n_rows, props, seed)
    return Scenario(cfg, {name: df.iloc[idx] for name, idx in parts.items()})


@st.composite
def scenarios(draw):
    n_rows = draw(st.integers(90, 150))
    seed = draw(st.integers(0, 10_000))
    test = draw(st.sampled_from([0.1, 0.2, 0.3]))
    props = {"train": 0.4, "validation": 0.1, "test": test, "history": 0.5 - test}
    return _scenario(n_rows, seed, props)


@settings(max_examples=100, deadline=None, suppress_health_check=list(HealthCheck))
@given(scenario=scenarios())
def test_test_split_rows_never_reach_training_candidate_or_student(scenario):
    test_idx = set(scenario.splits["test"].index)
    assert test_idx  # the property is vacuous without Test_Split rows

    fit_seen: list[set] = []  # row indexes of every organ/candidate training frame
    eval_seen: list[set] = []  # row indexes of every candidate evaluation frame
    student_seen: list[set] = []  # row indexes of student train + holdout records
    real_fit, real_predict, real_partition = (
        trainer.fit_family, transplant.AdaptedEstimator.predict_proba,
        reconstruction.partition_history)

    def fit_spy(family, X, y, seed):
        fit_seen.append(set(X.index))
        return real_fit(family, X, y, seed)

    def predict_spy(self, X):
        eval_seen.append(set(X.index))
        return real_predict(self, X)

    def partition_spy(records, seed, fraction):
        train, holdout = real_partition(records, seed, fraction)
        student_seen.append({r.row_index for r in train + holdout})
        return train, holdout

    with tempfile.TemporaryDirectory() as tmp, patch.object(
        trainer, "fit_family", fit_spy
    ), patch.object(transplant.AdaptedEstimator, "predict_proba", predict_spy), patch.object(
        reconstruction, "partition_history", partition_spy
    ):
        data = Path(tmp)
        registry = ModelRegistry(data)
        tr = Trainer(registry)
        base = {m.organ_id: m for m in tr.train_base_organs(scenario)}
        cand = tr.train_transplant_candidate(scenario, "logreg")
        revision = GraphRevision(
            revision_id="rev-1",
            spec=parse_graph_spec(_three_organ_graph({k: m.version for k, m in base.items()})))

        # Organ training inputs.
        assert fit_seen and all(s == set(scenario.splits["train"].index) for s in fit_seen)

        # Candidate evaluation inputs.
        target = base["logreg"]
        TransplantService(registry, None, lambda e: None, lambda r: None).evaluate(
            cand, build_adapter(cand, target), scenario)
        assert eval_seen and all(s == set(scenario.splits["validation"].index) for s in eval_seen)

        # Inference_History: a Test_Split run must record nothing; a History_Split run feeds the student.
        store = HistoryStore(data / "history.sqlite")
        ex = Executor(registry, store)
        ex.run(revision, scenario, "test", "run-test", lambda e: None)
        assert store.read_for_run("run-test") == []
        ex.run(revision, scenario, "history", "run-hist", lambda e: None)
        registry.set_availability("logreg", target.version, "unavailable")
        ReconstructionTrainer(registry, store, lambda e: None).reconstruct(
            "logreg", target.version, scenario)
        store.close()

    assert student_seen and all(s == set(scenario.splits["history"].index) for s in student_seen)
    for seen in (*fit_seen, *eval_seen, *student_seen):
        assert seen.isdisjoint(test_idx)
