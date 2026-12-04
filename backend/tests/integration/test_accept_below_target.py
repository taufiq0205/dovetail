"""Acceptance: below-target reconstruction is reported, not hidden (R5.1, R8.1)."""
import pytest
from fastapi.testclient import TestClient
from dovetail.api.app import create_app
pytestmark = pytest.mark.integration


def _assert_below_target(client):
    body = client.get("/comparison").json()
    assert body["meets_recovery_threshold"] is False
    assert body["gap_recovery"] is not None
    assert body["gap_recovery"] < body["recovery_threshold"] == 0.7
    assert body["agreement"] is not None
    assert body["majority_prediction_agreement"] is not None


def test_below_target_via_steps_then_demo_run(tmp_data_dir):
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    last = None
    for _ in range(5):
        r = client.post("/demo/step")
        assert r.status_code == 200
        last = r.json()
    assert last["step"] == "reconstruction" and last["next_step"] is None
    _assert_below_target(client)
    assert client.post("/demo/reset").status_code == 200
    assert client.post("/demo/run").status_code == 200
    _assert_below_target(client)
