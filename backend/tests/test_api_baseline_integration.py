"""Baseline flow through the HTTP API (R5.5, R5.7, R6.1, R6.4)."""
import time

from fastapi.testclient import TestClient

from dovetail.api.app import create_app
from test_api_app import _three_organ_graph  # shared graph builder

RUN_BUDGET_S = 10


def test_baseline_run_over_api(tmp_data_dir):
    client = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    assert client.post("/scenario/load").status_code == 200
    organs = client.post("/organs/train-base").json()
    doc = _three_organ_graph({o["organ_id"]: o["version"] for o in organs})
    rid = client.post("/graph", json=doc).json()["revision_id"]
    assert client.post(f"/graph/{rid}/activate").status_code == 200

    start = time.perf_counter()
    resp = client.post("/runs", json={"split": "test"})
    elapsed = time.perf_counter() - start
    assert resp.status_code == 201
    assert elapsed < RUN_BUDGET_S

    result = resp.json()
    test_df = client.app.state.dovetail.scenario.splits["test"]
    test_rows = len(test_df)
    indices = [p["row_index"] for p in result["predictions"]]
    assert len(indices) == test_rows and set(indices) == set(test_df.index)  # R5.5
    assert result["vital_signs"]["completed_predictions"] == test_rows
    assert result["vital_signs"]["primary_metric"] is not None  # R6.1
    assert result["degraded"] is False

    cmp = client.get("/comparison").json()
    assert cmp["beats_majority"] is True  # R6.4
