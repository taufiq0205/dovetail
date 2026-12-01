# Feature: dovetail-mvp, Property 43: Every Run_Event carries its required fields
"""Validates: Requirements 16.1, 16.2"""
import shutil
import tempfile
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st
from dovetail.api.app import create_app
from dovetail.api.events import EventBus
from dovetail.settings import WORKSPACE_ROOT

OPS = ("activate", "run", "inject", "restore", "transplant", "reconstruct")
# run_started and run_completed always belong to a run; so do events the executor emits mid-run.
RUN_BOUND = {"run_started", "run_completed"}
CAPTURED: list = []


@lru_cache(maxsize=1)
def _env():
    """One real app on the small scenario, with base organs trained and a revision active."""
    from test_api_app import _three_organ_graph
    data_dir = Path(tempfile.mkdtemp()) / "data"
    data_dir.mkdir()
    shutil.copytree(WORKSPACE_ROOT / "data" / "scenario", data_dir / "scenario")
    client = TestClient(create_app(data_dir, "http://localhost:3000"))
    assert client.post("/scenario/load").status_code == 200
    organs = client.post("/organs/train-base").json()
    versions = {o["organ_id"]: o["version"] for o in organs}
    rid = client.post("/graph", json=_three_organ_graph(versions)).json()["revision_id"]
    assert client.post(f"/graph/{rid}/activate").status_code == 200
    # Capturing emitter: wrap the one bus every service and router emits through.
    original = EventBus.__call__

    def capture(self, event):
        CAPTURED.append(event)
        original(self, event)
    EventBus.__call__ = capture
    return client, rid, versions["logreg"]


def _apply(client, rid, logreg_version, op):
    """Fire one operation; non-2xx replies are fine, events are what we check."""
    post = client.post
    if op == "activate":
        post(f"/graph/{rid}/activate")
    elif op == "run":
        post("/runs", json={"split": "test"})
        post("/runs", json={"split": "history"})
    elif op == "inject":
        post("/failures/disable-node", json={"node_id": "logreg"})
        post("/failures/unavailable-artifact",
             json={"organ_id": "logreg", "version": logreg_version})
    elif op == "restore":
        post("/failures/restore", json={"node_id": "logreg", "organ_id": "logreg",
                                        "version": logreg_version})
    elif op == "transplant":
        cand = post("/organs/train-candidate", json={"node_id": "logreg"})
        if cand.status_code in (200, 201):
            c = cand.json()
            body = {"organ_id": c["organ_id"], "version": c["version"], "node_id": "logreg"}
            for mode in ("check", "evaluate", "activate"):
                post("/transplant", json={**body, "mode": mode})
    else:
        post("/reconstruct", json={"organ_id": "logreg", "version": logreg_version})


# Each example runs real (tiny) trainings and runs through the API, so 100 examples of up to
# 5 operations is slow; 12 examples cover every operation kind without minutes of runtime.
@settings(max_examples=12, deadline=None)
@given(ops=st.lists(st.sampled_from(OPS), min_size=1, max_size=5))
def test_every_emitted_event_carries_required_fields(ops):
    client, rid, logreg_version = _env()
    start = len(CAPTURED)
    for op in ops:
        _apply(client, rid, logreg_version, op)
    for ev in CAPTURED[start:]:
        assert ev.event_type, ev
        assert isinstance(ev.revision_id, str) and ev.revision_id, ev
        assert isinstance(ev.node_ids, list) and all(isinstance(n, str) for n in ev.node_ids), ev
        datetime.fromisoformat(ev.timestamp)
        if ev.event_type in RUN_BOUND:
            assert ev.run_id, ev
    if "run" in ops:
        assert any(e.event_type == "run_started" for e in CAPTURED[start:])
