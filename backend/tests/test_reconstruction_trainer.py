"""Validates: Requirements 13.5, 13.6, 13.9, 13.10 (Reconstruction_Trainer)."""
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier

from dovetail.domain.history import HistoryRecord
from dovetail.domain.organs import OrganMetadata
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.reconstruction import (
    ReconstructionPreconditionError, ReconstructionTrainer, StudentEstimator,
    build_training_set)
from dovetail.services.registry import ModelRegistry

FEATURES = ["a", "b"]
ORDER = ["c", "a", "b"]  # deliberately not sorted
FAILED = "teacher"


def _scenario(min_records=20) -> Scenario:
    cfg = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURES, label_column="y",
        random_seed=7, split_proportions={"train": 0.5, "validation": 0.1, "test": 0.2,
                                          "history": 0.2},
        primary_metric="accuracy", transplant_threshold=0.0,
        min_history_records=min_records, recovery_threshold=0.5)
    return Scenario(cfg, {})


def _label(a: float) -> str:
    return ORDER[0] if a < 1 else ORDER[1] if a < 2 else ORDER[2]


def _records(n=120, with_proba=True, version=1) -> list[HistoryRecord]:
    rng = np.random.default_rng(0)
    out = []
    for i in range(n):
        a, b = float(rng.uniform(0, 3)), float(rng.uniform(0, 1))
        cls = _label(a)
        proba = [0.8 if c == cls else 0.1 for c in ORDER] if with_proba else None
        out.append(HistoryRecord(
            run_id="r", revision_id="v", node_id="n", organ_id=FAILED, organ_version=version,
            row_index=i, inputs={"a": a, "b": b}, predicted_class=cls, proba=proba,
            class_ordering=list(ORDER) if with_proba else None))
    return out


class _History:
    def __init__(self, records):
        self._records = records

    def read_for_organ(self, organ_id, version):
        return list(self._records)


@pytest.fixture
def registry(tmp_path):
    reg = ModelRegistry(tmp_path)
    meta = reg.register({"dummy": 1}, OrganMetadata(
        organ_id=FAILED, version=0, model_family="random_forest", feature_schema=FEATURES,
        class_ordering=ORDER, artifact_location="", availability="available"))
    reg.set_availability(meta.organ_id, meta.version, "unavailable")
    return reg, meta


def _trainer(registry, records, events):
    return ReconstructionTrainer(registry, _History(records), events.append)


def test_soft_distillation_when_probabilities_recorded(registry):
    reg, meta = registry
    events = []
    out = _trainer(reg, _records(with_proba=True), events).reconstruct(
        FAILED, meta.version, _scenario())
    assert out.distillation == "soft"  # R13.5
    assert out.eligible and out.agreement > out.majority_agreement
    assert out.train_records + out.holdout_records == 120
    steps = [e.payload["step"] for e in events]
    assert steps == ["preconditions", "partition", "train", "evaluate"]


def test_hard_distillation_when_classes_only(registry):
    reg, meta = registry
    out = _trainer(reg, _records(with_proba=False), []).reconstruct(
        FAILED, meta.version, _scenario())
    assert out.distillation == "hard"  # R13.6
    assert out.eligible


def test_hard_labels_flag_forces_hard_distillation(registry):
    reg, meta = registry
    out = _trainer(reg, _records(with_proba=True), []).reconstruct(
        FAILED, meta.version, _scenario(), hard_labels=True)
    assert out.distillation == "hard"  # R10.1


def test_soft_and_hard_students_use_same_train_rows(registry, monkeypatch):
    import dovetail.services.reconstruction as rec
    reg, meta = registry
    seen = []
    real = rec.build_training_set
    monkeypatch.setattr(rec, "build_training_set", lambda train, *a: (
        seen.append([r.row_index for r in train]), real(train, *a))[1])
    trainer = _trainer(reg, _records(), [])
    soft = trainer.reconstruct(FAILED, meta.version, _scenario())
    hard = trainer.reconstruct(FAILED, meta.version, _scenario(), hard_labels=True)
    assert (soft.distillation, hard.distillation) == ("soft", "hard")
    assert len(seen) == 2 and seen[0] == seen[1]  # R10.1
    assert soft.train_records == hard.train_records and soft.holdout_records == hard.holdout_records


def test_build_training_set_modes():
    soft_X, soft_y, w, mode = build_training_set(_records(5), FEATURES, ORDER)
    assert mode == "soft" and len(soft_y) == 15 and len(w) == 15 and len(soft_X) == 15
    X, y, w, mode = build_training_set(_records(5, with_proba=False), FEATURES, ORDER)
    assert mode == "hard" and w is None and len(y) == 5
    # one record without probabilities forces the classes-only branch
    mixed = _records(5)
    mixed[0] = HistoryRecord(**{**mixed[0].__dict__, "proba": None, "class_ordering": None})
    assert build_training_set(mixed, FEATURES, ORDER)[3] == "hard"


def test_student_metadata_and_ordering(registry):
    reg, meta = registry
    out = _trainer(reg, _records(), []).reconstruct(FAILED, meta.version, _scenario())
    sm = reg.get_meta(out.organ_id, out.organ_version)
    assert sm.model_family == "student"  # R13.9
    assert sm.organ_id == f"student-{FAILED}"
    assert sm.feature_schema == FEATURES and sm.class_ordering == ORDER
    assert sm.availability == "available"
    est = reg.load_estimator(out.organ_id, out.organ_version)
    proba = est.predict_proba(
        pd.DataFrame([[0.5, 0.5], [1.5, 0.5], [2.5, 0.5]], columns=FEATURES))
    assert proba.shape == (3, 3)  # R13.10: columns follow the failed organ's ordering
    assert [ORDER[i] for i in proba.argmax(axis=1)] == ["c", "a", "b"]


def test_student_pads_classes_missing_from_hard_labels():
    X = pd.DataFrame({"a": [0.0, 1.0, 0.1, 1.1], "b": [0.0] * 4})
    forest = RandomForestClassifier(random_state=0).fit(X, ["b", "a", "b", "a"])
    p = StudentEstimator(forest, ORDER).predict_proba(X)
    assert p.shape == (4, 3) and np.all(p[:, 0] == 0)  # "c" never seen
    assert np.allclose(p.sum(axis=1), 1.0)


def test_rejects_available_organ(tmp_path):
    reg = ModelRegistry(tmp_path)
    meta = reg.register({"dummy": 1}, OrganMetadata(
        organ_id=FAILED, version=0, model_family="random_forest", feature_schema=FEATURES,
        class_ordering=ORDER, artifact_location="", availability="available"))
    events = []
    with pytest.raises(ReconstructionPreconditionError):
        _trainer(reg, _records(), events).reconstruct(FAILED, meta.version, _scenario())
    assert events[0].payload["reason"] == "organ_available"


def test_rejects_insufficient_history(registry):
    reg, meta = registry
    with pytest.raises(ReconstructionPreconditionError) as e:
        _trainer(reg, _records(10), []).reconstruct(FAILED, meta.version, _scenario(50))
    assert (e.value.available, e.value.required) == (10, 50)


@pytest.mark.integration
def test_student_training_on_real_history_within_budget(tmp_data_dir):
    import time
    from fastapi.testclient import TestClient
    from dovetail.api.app import create_app
    from test_api_app import _three_organ_graph

    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    state = client.app.state.dovetail
    assert client.post("/scenario/load").status_code == 200
    organs = client.post("/organs/train-base").json()
    versions = {o["organ_id"]: o["version"] for o in organs}
    rid = client.post("/graph", json=_three_organ_graph(versions)).json()["revision_id"]
    client.post(f"/graph/{rid}/activate")
    assert client.post("/runs", json={"split": "history"}).status_code == 201
    state.registry.set_availability("logreg", versions["logreg"], "unavailable")

    start = time.perf_counter()
    out = ReconstructionTrainer(state.registry, state.history, state.bus).reconstruct(
        "logreg", versions["logreg"], state.scenario)
    elapsed = time.perf_counter() - start
    print(f"student training took {elapsed:.2f}s ({out.distillation})")

    assert elapsed < 120
    assert out.organ_id == "student-logreg"
