"""Validates: Requirements 11.6, 12.4, 12.5."""
from test_api_transplant import degraded  # noqa: F401  (reused fixture)


def _activate(client, node_id="logreg"):
    cand = client.post("/organs/train-candidate", json={"node_id": node_id}).json()
    out = client.post("/transplant", json={
        "organ_id": cand["organ_id"], "version": cand["version"],
        "node_id": node_id, "mode": "activate"}).json()
    assert out["activated"]
    return cand


def test_recovering_until_first_successful_run_then_healthy(degraded):  # noqa: F811
    client, _ = degraded
    state = client.app.state.dovetail
    _activate(client)
    assert state.recovering_node_id == "logreg"  # Recovering before any run
    run = client.post("/runs", json={"split": "test"}).json()
    assert not run["degraded"]
    assert state.recovering_node_id is None  # Healthy after the first successful run
    client.post("/runs", json={"split": "test"})
    assert state.recovering_node_id is None  # stays Healthy


def test_transplanted_vs_degraded_difference_is_reported(degraded):  # noqa: F811
    client, _ = degraded
    degraded_metric = client.app.state.dovetail.run_results[
        client.app.state.dovetail.degraded_run_id].vital_signs.primary_metric
    _activate(client)
    run = client.post("/runs", json={"split": "test"}).json()
    diff = run["metric_diff_vs_degraded"]
    assert diff is not None
    assert abs(diff - (run["vital_signs"]["primary_metric"] - degraded_metric)) < 1e-9
    assert client.get("/comparison").json()["transplanted_vs_degraded"] == diff


def test_candidate_family_or_config_differs_from_failed_organ(degraded):  # noqa: F811
    client, _ = degraded
    st = client.app.state.dovetail
    cand = client.post("/organs/train-candidate", json={"node_id": "logreg"}).json()
    ver = next(o.version for o in st.registry.list_organs() if o.organ_id == "logreg")
    failed = st.registry.get_meta("logreg", ver)
    new = st.registry.get_meta(cand["organ_id"], cand["version"])
    assert new.organ_id != failed.organ_id
    assert new.model_family != failed.model_family
