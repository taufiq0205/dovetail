"""Soft versus hard distillation comparison through GET /comparison (R10.1, R10.2)."""
import pytest
from fastapi.testclient import TestClient
from dovetail.api.app import create_app
pytestmark = pytest.mark.integration
def test_comparison_returns_soft_and_hard_when_flag_set(tmp_data_dir, monkeypatch):
    monkeypatch.setenv("DOVETAIL_DISTILLATION_COMPARE", "1")
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    assert client.post("/demo/run").status_code == 200
    dist = client.get("/comparison").json()["distillation"]
    assert set(dist) == {"soft", "hard"}
    for entry in dist.values():
        assert set(entry) >= {"agreement", "macro_f1"}
        assert 0.0 <= entry["agreement"] <= 1.0 and 0.0 <= entry["macro_f1"] <= 1.0
