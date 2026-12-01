"""Demo routes: one event per step, failed-check event and 409, reset (R19.1-R19.4)."""
import json

import pytest
from fastapi.testclient import TestClient

from dovetail.api import routers
from dovetail.api.app import create_app
from dovetail.services.demo import STEPS, DemoCheckFailure, DemoRunner


@pytest.fixture
def client(tmp_data_dir):
    return TestClient(create_app(tmp_data_dir, "http://localhost:3000"))


def _drain(ws, until: str) -> list[dict]:
    events = []
    while True:
        events.append(json.loads(ws.receive_text()))
        if events[-1]["event_type"] == until:
            return events


def test_run_emits_one_event_per_step_in_order(client):
    with client.websocket_connect("/events") as ws:
        resp = client.post("/demo/run")
        assert resp.status_code == 200
        steps = []
        while len(steps) < len(STEPS):
            steps.append(_drain(ws, "demo_step")[-1])
    assert [e["payload"]["step"] for e in steps] == list(STEPS)
    assert [s["step"] for s in resp.json()["steps"]] == list(STEPS)
    assert steps[1]["payload"]["primary_metric"] is None  # failure step
    assert all(e["revision_id"] for e in steps)
    assert all(isinstance(e["payload"]["primary_metric"], float)
               for i, e in enumerate(steps) if i != 1)


def test_failed_check_emits_event_and_returns_409(client, monkeypatch):
    class Failing(DemoRunner):
        def _failure(self):
            raise DemoCheckFailure("failure", 0.25, 0.5)

    monkeypatch.setattr(routers.demo, "DemoRunner", Failing)
    with client.websocket_connect("/events") as ws:
        resp = client.post("/demo/run")
        ev = _drain(ws, "demo_check_failed")[-1]
    assert resp.status_code == 409
    assert resp.json()["step"] == "failure"
    assert ev["payload"] == {"step": "failure", "measured": 0.25, "threshold": 0.5}


def test_reset_reactivates_baseline_revision(client):
    client.post("/demo/run")
    state = client.app.state.dovetail
    resp = client.post("/demo/reset")
    assert resp.status_code == 200
    assert resp.json()["active_revision_id"] == state.demo_revision_id
    assert state.injector.disabled_nodes() == set() or not state.injector.disabled_nodes()
