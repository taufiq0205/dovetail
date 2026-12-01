# Feature: dovetail-mvp, Property 42: Run comparison uses identical test rows
"""Validates: Requirements 15.1"""
import shutil
import tempfile
from functools import lru_cache
from pathlib import Path

from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.api.app import create_app
from dovetail.settings import WORKSPACE_ROOT

STAGES = ("baseline", "degraded", "transplanted", "reconstructed")
STAGE_ATTR = {s: f"{s}_run_id" for s in STAGES}


@lru_cache(maxsize=1)
def _env():
    """One real app with a real baseline run on the Test_Split, built once."""
    from test_api_app import _three_organ_graph

    data_dir = Path(tempfile.mkdtemp()) / "data"
    data_dir.mkdir()
    shutil.copytree(WORKSPACE_ROOT / "data" / "scenario", data_dir / "scenario")
    client = TestClient(create_app(data_dir, "http://localhost:3000"))
    assert client.post("/scenario/load").status_code == 200
    organs = client.post("/organs/train-base").json()
    doc = _three_organ_graph({o["organ_id"]: o["version"] for o in organs})
    rid = client.post("/graph", json=doc).json()["revision_id"]
    assert client.post(f"/graph/{rid}/activate").status_code == 200
    assert client.post("/runs", json={"split": "test"}).status_code == 201
    return client, client.app.state.dovetail


@settings(max_examples=100, deadline=None)
@given(
    present=st.sets(st.sampled_from(STAGES), min_size=1),
    metrics=st.lists(st.floats(0.0, 1.0, allow_nan=False), min_size=4, max_size=4),
    seed=st.integers(0, 3),
)
def test_every_comparison_row_covers_the_same_test_rows(present, metrics, seed):
    client, state = _env()
    test_index = set(state.scenario.splits["test"].index)
    base = state.run_results[state.baseline_run_id]

    saved = {a: getattr(state, a) for a in STAGE_ATTR.values()}
    added = []
    try:
        for i, stage in enumerate(STAGES):
            if stage not in present:
                setattr(state, STAGE_ATTR[stage], None)
                continue
            # Stage runs come from the Test_Split; vary only metric, class and revision.
            preds = [p.model_copy(update={"predicted_class": f"c{(p.row_index + seed) % 3}"})
                     for p in base.predictions]
            vs = base.vital_signs.model_copy(update={"primary_metric": metrics[i]})
            rid = f"p42-{stage}"
            state.run_results[rid] = base.model_copy(
                update={"run_id": rid, "predictions": preds, "vital_signs": vs})
            added.append(rid)
            setattr(state, STAGE_ATTR[stage], rid)

        rows = client.get("/comparison").json()["rows"]
        assert {r["stage"] for r in rows} == present
        for row in rows:
            run = state.run_results[getattr(state, STAGE_ATTR[row["stage"]])]
            assert run.split == "test"
            assert {p.row_index for p in run.predictions} == test_index
            assert row["completed_predictions"] == len(test_index)
    finally:
        for a, v in saved.items():
            setattr(state, a, v)
        for rid in added:
            state.run_results.pop(rid, None)


def test_non_test_split_runs_never_become_comparison_stages():
    client, state = _env()
    before = (state.baseline_run_id, state.degraded_run_id,
              state.transplanted_run_id, state.reconstructed_run_id)
    resp = client.post("/runs", json={"split": "validation"})
    assert resp.status_code == 201
    after = (state.baseline_run_id, state.degraded_run_id,
             state.transplanted_run_id, state.reconstructed_run_id)
    assert after == before
    for r in client.get("/comparison").json()["rows"]:
        assert r["completed_predictions"] == len(state.scenario.splits["test"])
