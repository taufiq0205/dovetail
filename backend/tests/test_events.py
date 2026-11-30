import threading
from fastapi import FastAPI
from fastapi.testclient import TestClient
from dovetail.api.events import EventBus, make_events_router
from dovetail.domain.events import make_event


def test_make_event_stamps_iso_timestamp():
    from datetime import datetime
    e = make_event("run_started", "r1", None, ["n1"], {})
    datetime.fromisoformat(e.timestamp)
    assert e.revision_id == "r1" and e.node_ids == ["n1"]


def test_bus_delivers_worker_thread_event_to_websocket():
    bus = EventBus()
    app = FastAPI()
    app.include_router(make_events_router(bus))
    with TestClient(app).websocket_connect("/events") as ws:
        ev = make_event("health", "r1", "run1", ["n2"], {"k": 1})
        t = threading.Thread(target=bus, args=(ev,))
        t.start(); t.join()
        assert ws.receive_json()["event_type"] == "health"
