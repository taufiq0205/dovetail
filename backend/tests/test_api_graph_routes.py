"""Graph routes: submit (201/422), error ordering, activation + event."""
import pytest
from fastapi.testclient import TestClient
from dovetail.api.app import create_app

ORIGIN = "http://localhost:3000"


def _port(name, t):
    return {"name": name, "port_type": t}


def _edge(i, s, sp, t, tp):
    return {"edge_id": i, "source_node": s, "source_port": sp, "target_node": t, "target_port": tp}


def _doc(organ_id, version, wire=True):
    """src -> pre -> organ -> out; with wire=False the organ's input has no edge."""
    nodes = [
        {"node_id": "src", "kind": "Data_Source", "inputs": [], "outputs": [_port("out", "TabularFrame")]},
        {"node_id": "pre", "kind": "Preprocessor", "inputs": [_port("in", "TabularFrame")],
         "outputs": [_port("out", "FeatureMatrix")]},
        {"node_id": "m", "kind": "Organ_Node", "organ_id": organ_id, "organ_version": version,
         "inputs": [_port("in", "FeatureMatrix")], "outputs": [_port("out", "ClassProbabilities")]},
        {"node_id": "out", "kind": "Output", "inputs": [_port("in", "ClassProbabilities")], "outputs": []},
    ]
    edges = [_edge("e0", "src", "out", "pre", "in"), _edge("e2", "m", "out", "out", "in")]
    if wire:
        edges.append(_edge("e1", "pre", "out", "m", "in"))
    return {"nodes": nodes, "edges": edges}


@pytest.fixture
def client(tmp_data_dir):
    c = TestClient(create_app(tmp_data_dir, ORIGIN))
    assert c.post("/scenario/load").status_code == 200
    return c


@pytest.fixture
def valid_doc(client):
    organ = client.post("/organs/train-base").json()[0]
    return _doc(organ["organ_id"], organ["version"])


def test_accepted_spec_returns_revision_id(client, valid_doc):
    res = client.post("/graph", json=valid_doc)
    assert res.status_code == 201
    rid = res.json()["revision_id"]
    assert client.get(f"/graph/{rid}").json()["revision_id"] == rid
    assert client.get("/graph/active").status_code == 404  # storing does not activate


def test_invalid_spec_returns_ordered_errors(client):
    # Unwired input (UNCONNECTED_PORT) and unregistered organ (MISSING_ORGAN).
    res = client.post("/graph", json=_doc("ghost", 1, wire=False))
    assert res.status_code == 422
    errors = res.json()["errors"]
    assert [e["code"] for e in errors] == ["UNCONNECTED_PORT", "MISSING_ORGAN"]
    assert all(e["node_ids"] == ["m"] for e in errors)


def test_activation_sets_active_revision_and_emits_event(client, valid_doc):
    events = []
    client.app.state.dovetail.bus = events.append  # capture what the route emits
    rid = client.post("/graph", json=valid_doc).json()["revision_id"]
    assert events == []

    assert client.post(f"/graph/{rid}/activate").status_code == 200
    assert client.app.state.dovetail.active_revision_id == rid
    assert client.get("/graph/active").json()["revision_id"] == rid
    assert [e.event_type for e in events] == ["active_revision_changed"]
    assert events[0].revision_id == rid
    assert events[0].payload["previous_revision_id"] is None


def test_activate_unknown_revision_is_404_and_silent(client):
    events = []
    client.app.state.dovetail.bus = events.append
    assert client.post("/graph/rev-9999/activate").status_code == 404
    assert events == []
    assert client.app.state.dovetail.active_revision_id is None
