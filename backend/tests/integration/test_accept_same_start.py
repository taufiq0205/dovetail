"""Acceptance: both repairs start from the same degraded revision and are comparable
(R4.1, R4.2, R4.4, R6.1, R6.2, R6.4)."""
import pytest
from fastapi.testclient import TestClient

from dovetail.api.app import create_app

pytestmark = pytest.mark.integration


def test_repairs_share_start_and_row_count(tmp_data_dir):
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    steps = []
    for _ in range(5):
        r = client.post("/demo/step")
        assert r.status_code == 200
        steps.append(r.json())
    fallback = next(s for s in steps if s["step"] == "fallback")

    body = client.get("/comparison").json()
    repairs = {r["stage"]: r for r in body["repairs"]}
    assert set(repairs) == {"transplanted", "reconstructed"}
    for r in repairs.values():
        assert r["started_from_revision_id"] == fallback["revision_id"]
        assert r["evaluated_rows"] == body["test_rows"]
        assert r["time_to_recover_s"] > 0
    assert repairs["reconstructed"]["includes_transplant"] is True
