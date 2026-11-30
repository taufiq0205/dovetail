"""Failure injection, fallback, comparison and rollback over the HTTP API
(R8.4, R9.3, R9.6, R9.7, R10.2)."""
import json

import pytest
from fastapi.testclient import TestClient

from dovetail.api.app import create_app
from test_api_app import _three_organ_graph


def _drain(ws, until: str) -> list[dict]:
    events = []
    while True:
        ev = json.loads(ws.receive_text())
        events.append(ev)
        if ev["event_type"] == until:
            return events


@pytest.fixture
def ready(tmp_data_dir):
    """Client with a clean baseline run done; returns (client, revision_id)."""
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    client.post("/scenario/load")
    organs = client.post("/organs/train-base").json()
    doc = _three_organ_graph({o["organ_id"]: o["version"] for o in organs})
    rid = client.post("/graph", json=doc).json()["revision_id"]
    client.post(f"/graph/{rid}/activate")
    assert client.post("/runs", json={"split": "test"}).status_code == 201
    return client, rid


def test_injection_event_names_node_and_organ(ready):
    client, _ = ready
    with client.websocket_connect("/events") as ws:
        assert client.post("/failures/disable-node", json={"node_id": "logreg"}).status_code == 200
        ev = _drain(ws, "injection")[-1]
    assert ev["node_ids"] == ["logreg"]
    assert ev["payload"]["organ_id"] == "logreg"  # R8.4


def test_fallback_degrades_combiner_output_and_lists_nodes(ready):
    client, _ = ready
    client.post("/failures/disable-node", json={"node_id": "logreg"})
    with client.websocket_connect("/events") as ws:
        assert client.post("/runs", json={"split": "test"}).status_code == 201
        events = _drain(ws, "run_completed")
    states = {(e["node_ids"][0], e["payload"]["state"]) for e in events
              if e["event_type"] == "node_state"}
    assert {("logreg", "Failed"), ("cmb", "Degraded"), ("out", "Degraded")} <= states  # R9.3
    fb = next(e for e in events if e["event_type"] == "health"
              and e["payload"].get("kind") == "fallback")
    assert fb["payload"]["failed_node_ids"] == ["logreg"]  # R9.7
    assert sorted(fb["payload"]["surviving_node_ids"]) == ["histgb", "randforest"]


def test_degraded_vs_baseline_difference_reported(ready):
    client, _ = ready
    base = client.get("/comparison").json()
    assert base["degraded_vs_baseline"] is None
    client.post("/failures/disable-node", json={"node_id": "logreg"})
    run = client.post("/runs", json={"split": "test"}).json()
    assert run["degraded"] is True
    cmp = client.get("/comparison").json()
    by_stage = {r["stage"]: r["primary_metric"] for r in cmp["rows"]}
    assert cmp["degraded_vs_baseline"] == pytest.approx(
        by_stage["degraded"] - by_stage["baseline"])  # R9.6
    assert run["metric_diff_vs_baseline"] == pytest.approx(cmp["degraded_vs_baseline"])


def test_rollback_without_last_working_is_409(tmp_data_dir):
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    assert client.post("/rollback").status_code == 409


def test_rollback_activates_last_working_and_emits_event(ready):
    client, rid = ready
    state = client.app.state.dovetail
    state.active_revision_id = "rev-other"  # simulate a later, non-working activation
    with client.websocket_connect("/events") as ws:
        resp = client.post("/rollback")
        ev = _drain(ws, "active_revision_changed")[-1]
    assert resp.json() == {"active_revision_id": rid}
    assert state.active_revision_id == state.last_working_revision_id == rid  # R10.2
    assert ev["revision_id"] == rid
    assert ev["payload"] == {"previous_revision_id": "rev-other", "reason": "rollback"}
