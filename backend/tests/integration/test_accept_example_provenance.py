"""Acceptance: held-out example provenance (R4.4, R7.1, R7.8-R7.11)."""
import pytest
from fastapi.testclient import TestClient

from dovetail.api.app import create_app
from dovetail.domain.reconstruction import partition_history
from test_api_app import _three_organ_graph

pytestmark = pytest.mark.integration


@pytest.fixture
def failed(tmp_data_dir):
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    client.post("/scenario/load")
    organs = client.post("/organs/train-base").json()
    versions = {o["organ_id"]: o["version"] for o in organs}
    rid = client.post("/graph", json=_three_organ_graph(versions)).json()["revision_id"]
    client.post(f"/graph/{rid}/activate")
    assert client.post("/runs", json={"split": "history"}).status_code == 201
    assert client.post("/runs", json={"split": "test"}).status_code == 201
    client.post("/failures/disable-node", json={"node_id": "logreg"})
    assert client.post("/runs", json={"split": "test"}).json()["degraded"]
    r = client.post("/failures/unavailable-artifact", json={
        "organ_id": "logreg", "version": versions["logreg"], "node_id": "logreg"})
    assert r.status_code == 200
    return client, tmp_data_dir, versions["logreg"]


def test_examples_409_before_reconstruction(failed):
    client, _, _ = failed
    assert client.get("/comparison/examples").status_code == 409


def test_examples_provenance(failed, monkeypatch):
    client, data_dir, ver = failed
    body = client.post("/reconstruct", json={"organ_id": "logreg", "version": ver}).json()
    state = client.app.state.dovetail

    # logreg v1 stays unavailable, with its file in quarantine/
    assert state.registry.get_meta("logreg", ver).availability == "unavailable"
    assert (data_dir / "quarantine" / "logreg" / str(ver) / "model.joblib").is_file()

    loaded = []
    real = state.registry.load_estimator
    monkeypatch.setattr(state.registry, "load_estimator",
                        lambda o, v: (loaded.append(o), real(o, v))[1])
    r = client.get("/comparison/examples")
    assert r.status_code == 200
    ex = r.json()
    assert "logreg" not in loaded and loaded == [body["organ_id"]]

    seed = state.scenario.config.random_seed
    records = state.history.read_for_organ("logreg", ver)
    train, holdout = partition_history(records, seed, 0.2)
    holdout = [h for h in holdout if h.proba is not None]
    train_rows = {t.row_index for t in train}
    holdout_rows = {h.row_index for h in holdout}

    assert ex["examples"]
    for e in ex["examples"]:
        assert e["row_index"] in holdout_rows
        assert e["row_index"] not in train_rows
        assert len(e["original_proba"]) == len(e["student_proba"]) == len(ex["class_order"])
    assert ex["seed"] == seed
    assert ex["holdout_fraction"] == 0.2
    assert ex["holdout_rows"] == len(holdout)
    assert ex["student"] == {"organ_id": body["organ_id"], "version": body["organ_version"]}
