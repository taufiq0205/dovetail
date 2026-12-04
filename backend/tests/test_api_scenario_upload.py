"""Dataset upload, catalog, live swap and reset-default."""
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from dovetail.api import routers
from dovetail.api.app import create_app
from dovetail.services.demo import DemoCheckFailure, DemoRunner


def csv_bytes(rows: int = 300, classes: int = 3, label: str = "label", **extra) -> bytes:
    rng = np.random.default_rng(1)
    y = np.arange(rows) % classes
    df = pd.DataFrame({f"f{i}": rng.normal(loc=y * 2.0, size=rows) for i in range(4)})
    df[label] = [f"c{v}" for v in y]
    return df.assign(**extra).to_csv(index=False).encode()


@pytest.fixture
def client(tmp_data_dir):
    return TestClient(create_app(tmp_data_dir, "http://localhost:3000"))


def upload(client, raw=None, filename="my data.csv", **form):
    form.setdefault("label_column", "label")
    return client.post("/scenario/upload", data=form,
                       files={"file": (filename, csv_bytes() if raw is None else raw, "text/csv")})


def active(client) -> dict:
    return client.get("/scenario/datasets").json()["active"]


def test_catalog_lists_presets_limits_and_bundled_active(client):
    body = client.get("/scenario/datasets").json()
    assert [p["id"] for p in body["presets"]] == [
        "statlog-heart", "yeast", "rice-cammeo-osmancik", "wine-quality-red"]
    yeast = body["presets"][1]
    assert yeast["settings"] == {"min_history_records": 148, "transplant_threshold": 0.3,
                                 "primary_metric": "macro_f1"}
    assert any("Reconstruction" in n for n in yeast["notes"])
    assert (body["limits"]["min_rows"], body["limits"]["max_rows"], body["limits"]["max_features"]) \
        == (178, 20000, 60)
    assert "may fail" in body["limits"]["demo_note"]
    assert body["active"]["name"] == "Dry Bean" and body["active"]["source"] == "bundled"
    assert body["active"]["rows"] == 13611 and len(body["active"]["classes"]) == 7


def test_upload_swaps_the_active_dataset(client, tmp_data_dir):
    resp = upload(client)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["ok"] and body["rows"] == 300
    assert body["active"] == active(client)
    assert (body["active"]["dataset_id"], body["active"]["rows"], body["active"]["features"]) \
        == ("my-data", 300, 4)
    assert body["active"]["classes"] == ["c0", "c1", "c2"] and body["active"]["source"] == "upload"
    cfg = json.loads((tmp_data_dir / "custom/scenario/scenario_config.json").read_text())
    assert cfg["min_history_records"] == 30 and cfg["random_seed"] == 42
    assert cfg["primary_metric"] == "macro_f1" and cfg["dataset_file"] == "dataset.csv"
    assert (tmp_data_dir / "scenario" / "dry_bean.csv").is_file()  # bundled data untouched
    assert client.post("/scenario/load").json()["config"]["dataset_id"] == "my-data"


def test_upload_clears_models_and_demo_state(client):
    upload(client)
    assert client.post("/organs/train-base").status_code == 201
    state = client.app.state.dovetail
    state.demo_completed.append("baseline")
    assert len(client.get("/organs").json()) == 3
    assert upload(client).status_code == 200
    assert client.get("/organs").json() == []
    assert state.demo_completed == [] and state.demo_revision_id is None
    assert state.revisions.list_ids() == []


def test_demo_runs_on_uploaded_data_or_stops_with_a_hint(client):
    upload(client)
    resp = client.post("/demo/run")
    assert resp.status_code in (200, 409)
    if resp.status_code == 409:
        assert "not broken" in resp.json()["hint"]


@pytest.mark.parametrize("raw,form,status,code", [
    (csv_bytes(color="red"), {}, 422, "feature_not_numeric"),
    (csv_bytes(rows=100), {}, 422, "too_few_rows"),
    (csv_bytes(classes=1), {}, 422, "too_few_classes"),
    (csv_bytes(), {"label_column": "nope"}, 422, "label_missing"),
    (b"", {}, 422, "not_csv"),
    (csv_bytes(), {"label_column": ""}, 422, "label_required"),
    (csv_bytes(), {"preset": "nope"}, 422, "unknown_preset"),
    (csv_bytes(), {"preset": "yeast"}, 422, "label_missing"),
])
def test_upload_errors_are_structured_and_change_nothing(client, raw, form, status, code):
    before = active(client)
    resp = upload(client, raw, **form)
    assert resp.status_code == status
    body = resp.json()
    assert body["ok"] is False and code in [e["code"] for e in body["errors"]]
    assert all({"code", "message"} <= e.keys() for e in body["errors"])
    assert active(client) == before


def test_text_column_error_names_the_column(client):
    msg = upload(client, csv_bytes(color="red")).json()["errors"][0]["message"]
    assert "`color` has text" in msg


def test_oversized_file_is_rejected(client, monkeypatch):
    monkeypatch.setattr(routers.scenario, "MAX_UPLOAD_BYTES", 100)
    resp = upload(client)
    assert resp.status_code == 413 and resp.json()["errors"][0]["code"] == "file_too_large"


def test_preset_applies_its_tested_settings(client, tmp_data_dir):
    resp = upload(client, csv_bytes(label="disease"), preset="statlog-heart", label_column="ignored")
    assert resp.status_code == 200, resp.text
    cfg = json.loads((tmp_data_dir / "custom/scenario/scenario_config.json").read_text())
    assert (cfg["dataset_id"], cfg["label_column"], cfg["min_history_records"]) \
        == ("statlog-heart", "disease", 27)
    assert resp.json()["active"]["name"] == "Statlog (Heart)"
    assert resp.json()["active"]["source"] == "preset"


def test_preset_history_requirement_is_enforced(client):
    # yeast needs 148 history rows; 300 rows give 60
    resp = upload(client, csv_bytes(label="site"), preset="yeast")
    assert [e["code"] for e in resp.json()["errors"]] == ["history_too_small"]


def test_hostile_names_never_reach_the_filesystem(client, tmp_data_dir):
    resp = upload(client, filename="../../evil.csv", dataset_id="../../../etc/passwd")
    assert resp.status_code == 200
    assert resp.json()["active"]["dataset_id"] == "etc-passwd"
    assert sorted(p.name for p in (tmp_data_dir / "custom/scenario").iterdir()) \
        == ["dataset.csv", "scenario_config.json"]
    assert not list(tmp_data_dir.parent.glob("evil*")) and not list(tmp_data_dir.glob("*.tmp-*"))


def test_upload_and_reset_refuse_while_a_run_is_in_progress(client):
    state = client.app.state.dovetail
    state.run_lock = SimpleNamespace(locked=lambda: True)
    assert upload(client).status_code == 409
    assert client.post("/scenario/reset-default").status_code == 409
    assert active(client)["name"] == "Dry Bean"


def test_reset_default_restores_dry_bean_and_clears_models(client, tmp_data_dir):
    upload(client)
    client.post("/organs/train-base")
    resp = client.post("/scenario/reset-default")
    assert resp.status_code == 200
    assert resp.json()["active"]["name"] == "Dry Bean" and active(client)["rows"] == 13611
    assert client.get("/organs").json() == []
    assert not (tmp_data_dir / "custom").exists()
    assert (tmp_data_dir / "scenario" / "dry_bean.csv").is_file()


def test_uploaded_dataset_survives_a_restart(client, tmp_data_dir):
    upload(client)
    restarted = TestClient(create_app(tmp_data_dir, "http://localhost:3000"))
    assert active(restarted)["dataset_id"] == "my-data"


def test_failed_demo_check_includes_a_plain_hint(client, monkeypatch):
    class Failing(DemoRunner):
        def _failure(self):
            raise DemoCheckFailure("fallback", 0.25, 0.5)

    monkeypatch.setattr(routers.demo, "DemoRunner", Failing)
    body = client.post("/demo/run").json()
    assert (body["step"], body["measured"], body["threshold"]) == ("fallback", 0.25, 0.5)
    assert "your file is not broken" in body["hint"] and "logreg" in body["hint"]
