"""Transplant routes and Recovering -> Healthy (R11.1, R11.3, R12.1-12.5, R15.2)."""
import pytest
from fastapi.testclient import TestClient
from dovetail.api.app import create_app
from test_api_app import _three_organ_graph


@pytest.fixture
def degraded(tmp_data_dir):
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    client.post("/scenario/load")
    organs = client.post("/organs/train-base").json()
    rid = client.post("/graph", json=_three_organ_graph(
        {o["organ_id"]: o["version"] for o in organs})).json()["revision_id"]
    client.post(f"/graph/{rid}/activate")
    client.post("/runs", json={"split": "test"})
    client.post("/failures/disable-node", json={"node_id": "logreg"})
    assert client.post("/runs", json={"split": "test"}).json()["degraded"]
    return client, rid


def test_transplant_flow(degraded):
    client, degraded_rid = degraded
    cand = client.post("/organs/train-candidate", json={"node_id": "logreg"}).json()
    body = {"organ_id": cand["organ_id"], "version": cand["version"],
            "node_id": "logreg"}
    assert client.post("/transplant", json={**body, "mode": "check"}).json()["compatible"]
    ev = client.post("/transplant", json={**body, "mode": "evaluate"}).json()
    assert "score" in ev and client.app.state.dovetail.active_revision_id == degraded_rid
    out = client.post("/transplant", json={**body, "mode": "activate"}).json()
    state = client.app.state.dovetail
    assert out["activated"] and state.active_revision_id == out["revision_id"]
    assert state.recovering_node_id == "logreg"
    run = client.post("/runs", json={"split": "test"}).json()
    assert not run["degraded"] and run["metric_diff_vs_degraded"] is not None
    assert state.recovering_node_id is None  # Healthy after the first successful run
    rows = client.get("/comparison").json()["rows"]
    assert [r["stage"] for r in rows] == ["baseline", "degraded", "transplanted"]


def test_incompatible_candidate_is_422(degraded):
    client, _ = degraded
    st = client.app.state.dovetail
    ver = next(o.version for o in st.registry.list_organs() if o.organ_id == "randforest")
    meta = st.registry.get_meta("randforest", ver)
    bad = st.registry.register(
        st.registry.load_estimator("randforest", ver),
        meta.model_copy(update={"organ_id": "bad", "feature_schema": meta.feature_schema[1:]}))
    r = client.post("/transplant", json={"organ_id": "bad", "version": bad.version,
                                         "node_id": "logreg", "mode": "check"})
    assert r.status_code == 422
    assert r.json()["detail"]["missing_features"] == [meta.feature_schema[0]]
