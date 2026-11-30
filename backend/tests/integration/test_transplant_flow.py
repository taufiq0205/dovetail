"""Transplant flow through the HTTP API on the real scenario (R11.1, R11.2, R12.1, R12.2, R12.5)."""
import pytest
from fastapi.testclient import TestClient

from dovetail.api.app import create_app
from test_api_app import _three_organ_graph  # shared graph builder

pytestmark = pytest.mark.integration


def test_transplant_improves_on_degraded(tmp_data_dir):
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    state = client.app.state.dovetail
    assert client.post("/scenario/load").status_code == 200
    organs = client.post("/organs/train-base").json()
    rid = client.post("/graph", json=_three_organ_graph(
        {o["organ_id"]: o["version"] for o in organs})).json()["revision_id"]
    client.post(f"/graph/{rid}/activate")
    baseline = client.post("/runs", json={"split": "test"}).json()
    assert not baseline["degraded"]

    client.post("/failures/disable-node", json={"node_id": "logreg"})
    degraded = client.post("/runs", json={"split": "test"}).json()
    assert degraded["degraded"]

    cand = client.post("/organs/train-candidate", json={"node_id": "logreg"})
    assert cand.status_code == 201  # R11.1
    cand = cand.json()
    body = {"organ_id": cand["organ_id"], "version": cand["version"], "node_id": "logreg"}

    check = client.post("/transplant", json={**body, "mode": "check"}).json()
    assert check["compatible"]  # R12.1: adapter built
    assert check["missing_features"] == [] and check["mismatched_classes"] == []

    ev = client.post("/transplant", json={**body, "mode": "evaluate"}).json()
    assert ev["passed"] and ev["score"] >= ev["threshold"]  # R12.2
    assert state.active_revision_id != state.transplanted_revision_id  # evaluate does not activate

    out = client.post("/transplant", json={**body, "mode": "activate"}).json()
    assert out["activated"] and state.active_revision_id == out["revision_id"]

    run = client.post("/runs", json={"split": "test"}).json()
    assert not run["degraded"] and state.recovering_node_id is None  # R12.5
    assert (run["vital_signs"]["primary_metric"]
            > degraded["vital_signs"]["primary_metric"])
    assert run["metric_diff_vs_degraded"] > 0
