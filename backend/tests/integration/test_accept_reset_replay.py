"""Acceptance: reset and replay (R9.1-R9.4). CPU only, no outbound network."""
import socket
import pytest
from fastapi.testclient import TestClient
from dovetail.api.app import create_app
from dovetail.services.demo import STEPS
pytestmark = pytest.mark.integration
_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


@pytest.fixture
def client(tmp_data_dir, monkeypatch):
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "")
    real = socket.socket.connect

    def guarded(self, address, *a, **kw):
        host = address[0] if isinstance(address, tuple) else address
        if self.family != socket.AF_UNIX and host not in _LOOPBACK:
            raise OSError(f"outbound connection blocked: {host}")
        return real(self, address, *a, **kw)

    monkeypatch.setattr(socket.socket, "connect", guarded)
    return TestClient(create_app(tmp_data_dir, "http://localhost:3000"))


def _walk(client):
    steps = []
    for expected in STEPS:
        r = client.post("/demo/step")
        assert r.status_code == 200, r.text
        assert r.json()["step"] == expected
        steps.append(r.json())
    f1 = [round(row["primary_metric"], 4) for row in client.get("/comparison").json()["rows"]]
    rows = [e["row_index"] for e in client.get("/comparison/examples").json()["examples"]]
    return f1, rows


def test_reset_then_replay_is_identical(client):
    f1, rows = _walk(client)
    assert len(f1) == 4 and rows
    assert client.post("/demo/step").status_code == 409  # complete until reset
    assert client.post("/demo/reset").status_code == 200
    assert client.post("/demo/step").json()["step"] == "baseline"
    # finish the replay from the already-run baseline step
    for _ in STEPS[1:]:
        assert client.post("/demo/step").status_code == 200
    f1b = [round(r["primary_metric"], 4) for r in client.get("/comparison").json()["rows"]]
    rows_b = [e["row_index"] for e in client.get("/comparison/examples").json()["examples"]]
    assert f1b == f1
    assert rows_b == rows
