"""Demo_Sequence through the HTTP API: real forced failure, reset-and-rerun, reproducibility
(R19.1-R19.5). Complements test_demo_runner.py (service level) and test_api_demo.py (mocked failure)."""
import json

import pytest
from fastapi.testclient import TestClient

from dovetail.api.app import create_app
from dovetail.services.demo import STEPS
from dovetail.infra.scenario_loader import load_scenario

pytestmark = pytest.mark.integration


@pytest.fixture
def client(tmp_data_dir):
    return TestClient(create_app(tmp_data_dir, "http://localhost:3000"))


def _metrics(resp) -> list:
    assert resp.status_code == 200
    return [(s["step"], s["revision_id"] is not None, s["primary_metric"])
            for s in resp.json()["steps"]]


def test_real_failed_check_stops_run_then_reset_and_rerun_succeeds(client):
    state = client.app.state.dovetail
    state.scenario = load_scenario(state.data_dir / "scenario" / "scenario_config.json",
                                   state.data_dir)
    state.scenario.config.transplant_threshold = 1.1  # unreachable
    with client.websocket_connect("/events") as ws:  # keeps the app's event loop alive
        resp = client.post("/demo/run")
        events = []
        while not events or events[-1]["event_type"] != "demo_check_failed":
            events.append(json.loads(ws.receive_text()))
        assert resp.status_code == 409
        body = resp.json()
        assert body["step"] == "transplant" and body["threshold"] == 1.1
        assert isinstance(body["measured"], float)
        assert events[-1]["payload"] == {k: body[k] for k in ("step", "measured", "threshold")}
        done = [e["payload"]["step"] for e in events if e["event_type"] == "demo_step"]
        assert done == list(STEPS[:3])  # nothing after the failed step ran

        assert client.post("/demo/reset").status_code == 200
        assert state.active_revision_id == state.demo_revision_id
        state.scenario.config.transplant_threshold = 0.0
        assert [s[0] for s in _metrics(client.post("/demo/run"))] == list(STEPS)


def test_two_runs_from_reset_have_identical_step_metrics(client):
    first = _metrics(client.post("/demo/run"))
    assert client.post("/demo/reset").status_code == 200
    second = _metrics(client.post("/demo/run"))
    assert [s[0] for s in first] == list(STEPS)
    assert [s[2] for s in first] == [s[2] for s in second]
