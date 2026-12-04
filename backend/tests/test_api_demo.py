"""Demo routes: one event per step, failed-check event and 409, reset (R19.1-R19.4)."""
import json
import shutil
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from dovetail.api import routers
from dovetail.api.app import create_app
from dovetail.services.demo import STEPS, DemoCheckFailure, DemoRunner
from dovetail.settings import WORKSPACE_ROOT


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


@pytest.fixture(scope="module")
def stepped(tmp_path_factory):
    """One shared five-step walk (the demo is slow); also reused for the /demo/run check."""
    data_dir = tmp_path_factory.mktemp("stepped") / "data"
    data_dir.mkdir()
    shutil.copytree(WORKSPACE_ROOT / "data" / "scenario", data_dir / "scenario")
    c = TestClient(create_app(data_dir, "http://localhost:3000"))
    state = c.app.state.dovetail
    responses, events = [], []
    with c.websocket_connect("/events") as ws:
        for _ in STEPS:
            responses.append(c.post("/demo/step"))
            events.append(_drain(ws, "demo_step")[-1])
    before = (list(state.demo_completed), state.active_revision_id)
    sixth = c.post("/demo/step")
    after = (list(state.demo_completed), state.active_revision_id)
    with c.websocket_connect("/events"):  # the bus binds to the live socket's event loop
        run = c.post("/demo/run")
    return SimpleNamespace(responses=responses, events=events, sixth=sixth, before=before,
                           after=after, run=run, run_completed=list(state.demo_completed))


def test_five_steps_return_stages_in_order_with_matching_events(stepped):
    assert all(r.status_code == 200 for r in stepped.responses)
    bodies = [r.json() for r in stepped.responses]
    assert [b["step"] for b in bodies] == list(STEPS)
    assert [b["next_step"] for b in bodies] == [*STEPS[1:], None]
    assert [e["payload"]["step"] for e in stepped.events] == list(STEPS)
    for b, e in zip(bodies, stepped.events):
        assert e["revision_id"] == b["revision_id"]
        assert e["payload"]["primary_metric"] == b["primary_metric"]


def test_sixth_step_returns_409_and_leaves_state_unchanged(stepped):
    assert stepped.sixth.status_code == 409
    assert "reset" in stepped.sixth.json()["detail"]
    assert stepped.before == stepped.after
    assert stepped.after[0] == list(STEPS)


def test_run_marks_all_five_stages_complete(stepped):
    assert stepped.run.status_code == 200
    assert stepped.run_completed == list(STEPS)


def test_forced_check_failure_returns_409_and_keeps_demo_completed(client, monkeypatch):
    class Failing(DemoRunner):
        def _failure(self):
            raise DemoCheckFailure("failure", 0.25, 0.5)

    monkeypatch.setattr(routers.demo, "DemoRunner", Failing)
    state = client.app.state.dovetail
    assert client.post("/demo/step").status_code == 200  # baseline
    resp = client.post("/demo/step")
    assert resp.status_code == 409
    body = resp.json()
    assert (body["step"], body["measured"], body["threshold"]) == ("failure", 0.25, 0.5)
    assert state.demo_completed == ["baseline"]


def test_reset_reactivates_baseline_revision(client):
    client.post("/demo/run")
    state = client.app.state.dovetail
    resp = client.post("/demo/reset")
    assert resp.status_code == 200
    assert resp.json()["active_revision_id"] == state.demo_revision_id
    assert state.injector.disabled_nodes() == set() or not state.injector.disabled_nodes()
