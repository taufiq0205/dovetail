"""Smoke_Test_Suite: the full demo through the API on CPU, local-only guarantees (R20.1-R20.6)."""
import pytest
from fastapi.testclient import TestClient
from dovetail.api.app import create_app
from dovetail.services.demo import STEPS
from dovetail.settings import WORKSPACE_ROOT, Settings

pytestmark = pytest.mark.smoke


def _files(root):
    return {p for p in root.rglob("*") if p.is_file()}


def test_default_bind_host_is_loopback():
    assert Settings().host == "127.0.0.1"


def test_lockfiles_exist():
    assert (WORKSPACE_ROOT / "backend" / "uv.lock").is_file()
    assert (WORKSPACE_ROOT / "frontend" / "pnpm-lock.yaml").is_file()


def test_demo_through_api_writes_only_under_data_dir(tmp_path, tmp_data_dir, monkeypatch):
    monkeypatch.chdir(tmp_path)  # stray relative writes would land outside data_dir
    repo_data_before = _files(WORKSPACE_ROOT / "data")
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))

    resp = client.post("/demo/run")  # training, failure, fallback, transplant, reconstruction
    assert resp.status_code == 200, resp.text
    steps = resp.json()["steps"]
    assert [s["step"] for s in steps] == list(STEPS)

    written = _files(tmp_path)
    assert written, "the run should persist state"
    assert all(p.is_relative_to(tmp_data_dir) for p in written)
    assert _files(WORKSPACE_ROOT / "data") == repo_data_before
