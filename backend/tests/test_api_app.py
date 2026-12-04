"""API wiring: baseline flow, routing order, error mapping, CORS."""
import pytest
from fastapi.testclient import TestClient

from dovetail.api.app import create_app
from dovetail.domain.revisions import next_last_working
from dovetail.domain.run import Prediction, RunResult, VitalSigns

ORIGIN = "http://localhost:3000"


def _port(name, t):
    return {"name": name, "port_type": t}


def _edge(i, s, sp, t, tp):
    return {"edge_id": i, "source_node": s, "source_port": sp, "target_node": t, "target_port": tp}


def _three_organ_graph(versions):
    nodes = [
        {"node_id": "src", "kind": "Data_Source", "inputs": [], "outputs": [_port("out", "TabularFrame")]},
        {"node_id": "pre", "kind": "Preprocessor", "inputs": [_port("in", "TabularFrame")],
         "outputs": [_port("out", "FeatureMatrix")]},
        {"node_id": "cmb", "kind": "Combiner",
         "inputs": [_port(f"in{i}", "ClassProbabilities") for i in range(3)],
         "outputs": [_port("out", "ClassProbabilities")]},
        {"node_id": "out", "kind": "Output", "inputs": [_port("in", "ClassProbabilities")], "outputs": []},
    ]
    edges = [_edge("e0", "src", "out", "pre", "in"), _edge("e9", "cmb", "out", "out", "in")]
    for i, oid in enumerate(("logreg", "randforest", "histgb")):
        nodes.append({"node_id": oid, "kind": "Organ_Node", "organ_id": oid,
                      "organ_version": versions[oid],
                      "inputs": [_port("in", "FeatureMatrix")],
                      "outputs": [_port("out", "ClassProbabilities")]})
        edges += [_edge(f"a{i}", "pre", "out", oid, "in"), _edge(f"b{i}", oid, "out", "cmb", f"in{i}")]
    return {"nodes": nodes, "edges": edges}


@pytest.fixture
def client(tmp_data_dir):
    return TestClient(create_app(tmp_data_dir, ORIGIN))


def test_baseline_flow(client):
    assert client.post("/runs").status_code == 409  # nothing loaded yet
    assert client.post("/scenario/load").status_code == 200
    organs = client.post("/organs/train-base").json()
    assert len(client.get("/organs").json()) == 3
    doc = _three_organ_graph({o["organ_id"]: o["version"] for o in organs})
    rev = client.post("/graph", json=doc)
    assert rev.status_code == 201
    rid = rev.json()["revision_id"]
    assert client.get("/graph/active").status_code == 404
    assert client.post(f"/graph/{rid}/activate").status_code == 200
    assert client.get("/graph/active").json()["revision_id"] == rid
    assert client.get(f"/graph/{rid}").json()["revision_id"] == rid
    run = client.post("/runs", json={"split": "test"})
    assert run.status_code == 201
    body = run.json()
    assert client.get(f"/runs/{body['run_id']}").json()["run_id"] == body["run_id"]
    cmp = client.get("/comparison").json()
    assert cmp["rows"][0]["revision_id"] == rid
    assert cmp["beats_majority"] is True
    assert cmp["distillation"] is None  # R10.2: absent when the flag was off
    client.app.state.dovetail.distillation = {"soft": {"a": 1}, "hard": {"a": 2}}
    assert client.get("/comparison").json()["distillation"] == {"soft": {"a": 1}, "hard": {"a": 2}}
    assert client.app.state.dovetail.last_working_revision_id == rid


def test_error_mapping_and_cors(client):
    assert client.post("/graph", json={"nodes": "x"}).status_code == 422
    assert client.get("/graph/rev-9999").status_code == 404
    assert client.get("/runs/nope").status_code == 404
    client.post("/scenario/load")
    bad = client.post("/graph", json=_three_organ_graph({"logreg": 1, "randforest": 1, "histgb": 1}))
    assert bad.status_code == 422  # organs not registered
    assert {e["code"] for e in bad.json()["errors"]} == {"MISSING_ORGAN"}
    ok = client.options("/organs", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "GET"})
    assert ok.headers["access-control-allow-origin"] == ORIGIN
    other = client.options("/organs", headers={"Origin": "http://evil.example",
                                               "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in other.headers


def _result(rev, rows, degraded=False, failed=()):
    return RunResult(
        run_id="r", revision_id=rev, split="test",
        predictions=[Prediction(row_index=i, predicted_class="a") for i in range(rows)],
        vital_signs=VitalSigns(primary_metric=1.0, mean_confidence=1.0, total_latency_ms=1.0,
                               per_node_latency_ms={}, completed_predictions=rows,
                               peak_memory_bytes=0),
        executed_node_ids=[], degraded=degraded, failed_node_ids=list(failed),
    )


def test_next_last_working():
    assert next_last_working("a", _result("b", 3)) == "b"
    assert next_last_working("a", _result("b", 3, degraded=True)) == "a"
    assert next_last_working("a", _result("b", 3, failed=["n"])) == "a"
    assert next_last_working("a", _result("b", 3), expected_rows=4) == "a"
    assert next_last_working(None, _result("b", 0)) is None
