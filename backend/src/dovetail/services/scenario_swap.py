"""Switch the active dataset: build a config, install the files, and reset to a fresh baseline."""
import json
import os
import re
import shutil
from dataclasses import MISSING, fields
from uuid import uuid4

import pandas as pd

from dovetail.api.state import CUSTOM_DIR, AppState
from dovetail.domain.dataset_check import DEFAULT_SEED, DEFAULT_SPLITS, default_min_history
from dovetail.domain.dataset_presets import PRESETS, Preset, display_name
from dovetail.domain.scenario import Scenario
from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.demo import DemoRunner

# Fields that outlive a swap: services, stores and the lock. Everything else returns to its default.
_KEEP = {"data_dir", "registry", "executor", "injector", "revisions", "history", "bus",
         "run_lock", "scenario_root"}


def slug(text: str, fallback: str = "custom") -> str:
    """A dataset id made only of letters, digits, `_` and `-`."""
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-")[:40] or fallback


def build_config(dataset_id: str, label: str, features: list[str], rows: int,
                 preset: Preset | None = None) -> dict:
    s = preset.settings if preset else None
    return {
        "dataset_id": dataset_id, "dataset_file": "dataset.csv",
        "feature_columns": features, "label_column": label,
        "random_seed": DEFAULT_SEED, "split_proportions": DEFAULT_SPLITS,
        "primary_metric": s.primary_metric if s else "macro_f1",
        "transplant_threshold": s.transplant_threshold if s else 0.8,
        "min_history_records": s.min_history_records if s else default_min_history(rows),
        "recovery_threshold": 0.7,
    }


def _wipe(state: AppState) -> None:
    """Fresh baseline: the demo reset (history, demo state), then models, revisions, run state."""
    DemoRunner(state).reset()
    state.registry.clear()
    state.revisions.clear()
    state.history.clear()
    state.injector.clear()
    for f in fields(state):
        if f.name not in _KEEP:
            setattr(state, f.name, f.default if f.default is not MISSING else f.default_factory())


def install_custom(state: AppState, csv_bytes: bytes, config: dict) -> Scenario:
    """Write the files to a temp folder, check they load, then swap them in. Caller holds the run lock."""
    final = state.data_dir / CUSTOM_DIR
    tmp = state.data_dir / f"{CUSTOM_DIR}.tmp-{uuid4().hex}"
    try:
        (tmp / "scenario").mkdir(parents=True)
        (tmp / "scenario" / "dataset.csv").write_bytes(csv_bytes)
        config_path = tmp / "scenario" / "scenario_config.json"
        config_path.write_text(json.dumps(config, indent=2))
        scenario = load_scenario(config_path, tmp)
        _wipe(state)
        shutil.rmtree(final, ignore_errors=True)
        os.replace(tmp, final)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    state.scenario_root, state.scenario = final, scenario
    return scenario


def reset_default(state: AppState) -> Scenario:
    """Back to the bundled scenario in <data_dir>/scenario, which is never modified."""
    _wipe(state)
    shutil.rmtree(state.data_dir / CUSTOM_DIR, ignore_errors=True)
    state.scenario_root = state.data_dir
    return state.ensure_scenario()


def active_info(state: AppState) -> dict:
    sc = state.ensure_scenario()
    cfg = sc.config
    labels = pd.concat([df[cfg.label_column] for df in sc.splits.values()])
    source = ("bundled" if state.scenario_root == state.data_dir
              else "preset" if cfg.dataset_id in PRESETS else "upload")
    return {
        "dataset_id": cfg.dataset_id, "name": display_name(cfg.dataset_id), "source": source,
        "rows": sum(len(df) for df in sc.splits.values()), "features": len(cfg.feature_columns),
        "classes": sorted(labels.astype(str).unique()), "label_column": cfg.label_column,
    }
