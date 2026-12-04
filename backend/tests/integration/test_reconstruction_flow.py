"""Reconstruction path through the API (R13.1, R14.4, R14.5, R14.7)."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from dovetail.api.app import create_app
from dovetail.api.routers.runs import _reconstruction_metrics
from test_api_app import _three_organ_graph

pytestmark = pytest.mark.integration


@pytest.fixture
def failed(tmp_data_dir):
    """History run recorded, then logreg disabled (degraded run) and its artifact made unavailable."""
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    client.post("/scenario/load")
    organs = client.post("/organs/train-base").json()
    versions = {o["organ_id"]: o["version"] for o in organs}
    rid = client.post("/graph", json=_three_organ_graph(versions)).json()["revision_id"]
    client.post(f"/graph/{rid}/activate")
    assert client.post("/runs", json={"split": "history"}).status_code == 201
    assert client.post("/runs", json={"split": "test"}).status_code == 201  # baseline
    client.post("/failures/disable-node", json={"node_id": "logreg"})
    assert client.post("/runs", json={"split": "test"}).json()["degraded"]
    r = client.post("/failures/unavailable-artifact", json={
        "organ_id": "logreg", "version": versions["logreg"], "node_id": "logreg"})
    assert r.status_code == 200
    return client, rid, versions["logreg"]


def test_full_reconstruction_path(failed):
    client, degraded_rid, ver = failed
    state = client.app.state.dovetail
    r = client.post("/reconstruct", json={"organ_id": "logreg", "version": ver})
    assert r.status_code == 201
    body = r.json()
    assert body["eligible"] and body["agreement"] > body["majority_agreement"]
    assert body["organ_id"] == "student-logreg"  # R13.1 scoping itself is covered by property 34

    act = client.post(f"/reconstruct/{body['reconstruction_id']}/activate")
    assert act.status_code == 200 and act.json()["activated"]
    assert state.active_revision_id == act.json()["revision_id"]

    # R14.4: derived from the degraded starting point, only the failed node swapped
    new = state.revisions.get(act.json()["revision_id"])
    old = state.revisions.get(degraded_rid)
    for n_new, n_old in zip(new.nodes, old.nodes, strict=True):
        if n_old.node_id == "logreg":
            assert n_new.organ_id == body["organ_id"]
        else:
            assert n_new == n_old

    run = client.post("/runs", json={"split": "test"}).json()
    assert not run["degraded"]
    cmp = client.get("/comparison").json()
    assert [x["stage"] for x in cmp["rows"]] == ["baseline", "degraded", "reconstructed"]
    assert cmp["agreement"] == body["agreement"]
    assert cmp["majority_prediction_agreement"] == body["majority_agreement"]
    # R14.5: Gap_Recovery = (reconstructed - degraded) / (baseline - degraded)
    b, d, rc = (x["primary_metric"] for x in cmp["rows"])
    if b > d:
        assert cmp["gap_recovery"] == pytest.approx((rc - d) / (b - d))
        assert not cmp["gap_recovery_undefined"]
    else:
        assert cmp["gap_recovery"] is None and cmp["gap_recovery_undefined"]


def test_examples_409_before_reconstruction(failed):
    client, _, _ = failed
    assert client.get("/comparison/examples").status_code == 409


def test_examples_after_reconstruction(failed):
    client, _, ver = failed
    body = client.post("/reconstruct", json={"organ_id": "logreg", "version": ver}).json()
    r = client.get("/comparison/examples")
    assert r.status_code == 200
    ex = r.json()
    assert ex["student"] == {"organ_id": body["organ_id"], "version": body["organ_version"]}
    assert ex["failed"] == {"organ_id": "logreg", "version": ver}
    assert ex["holdout_rows"] == body["holdout_records"] and ex["holdout_fraction"] == 0.2
    assert sorted([e["rule"] for e in ex["examples"]] + ex["missing_rules"]) == [
        "confident_agreement", "disagreement", "uncertain"]
    for e in ex["examples"]:
        assert len(e["original_proba"]) == len(e["student_proba"]) == len(ex["class_order"])


def test_rejected_student_cannot_be_activated(failed):
    client, _, ver = failed
    body = client.post("/reconstruct", json={"organ_id": "logreg", "version": ver}).json()
    state = client.app.state.dovetail
    stored = state.reconstructions[body["reconstruction_id"]]
    stored.outcome = replace(stored.outcome, eligible=False)
    r = client.post(f"/reconstruct/{body['reconstruction_id']}/activate")
    assert r.status_code == 409


def test_reconstruct_refuses_available_artifact(failed):
    client, _, ver = failed
    state = client.app.state.dovetail
    state.registry.set_availability("logreg", ver, "available")
    r = client.post("/reconstruct", json={"organ_id": "logreg", "version": ver})
    assert r.status_code == 422


def _state_with(scores: tuple[float, float, float], agreement=0.9, majority=0.5):
    runs = {k: SimpleNamespace(vital_signs=SimpleNamespace(primary_metric=v))
            for k, v in zip(("b", "d", "r"), scores)}
    outcome = SimpleNamespace(agreement=agreement, majority_agreement=majority)
    return SimpleNamespace(
        run_results=runs, baseline_run_id="b", degraded_run_id="d", reconstructed_run_id="r",
        last_reconstruction_id="x", reconstructions={"x": SimpleNamespace(outcome=outcome)})


@pytest.mark.parametrize("scores,threshold,meets", [
    ((0.9, 0.5, 0.8), 0.7, True),    # gap 0.75 >= 0.7
    ((0.9, 0.5, 0.7), 0.7, False),   # gap 0.5 < 0.7
])
def test_recovery_threshold_report(scores, threshold, meets):
    out = _reconstruction_metrics(_state_with(scores), threshold)
    assert out["meets_recovery_threshold"] is meets
    assert out["agreement"] == 0.9 and out["majority_prediction_agreement"] == 0.5


def test_undefined_gap_report():
    out = _reconstruction_metrics(_state_with((0.5, 0.5, 0.6)), 0.7)
    assert out["gap_recovery"] is None and out["gap_recovery_undefined"]
    assert out["gap_recovery_note"] == "no baseline-to-degraded gap"
