# Feature: dovetail-mvp, Property 03: Invalid scenario config is rejected with the offending field
"""**Validates: Requirements 1.5**"""

import json
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.scenario import ScenarioConfigError
from dovetail.infra.scenario_loader import load_scenario

VALID = {
    "dataset_id": "tiny",
    "dataset_file": "tiny.csv",
    "feature_columns": ["a", "b"],
    "label_column": "y",
    "random_seed": 42,
    "split_proportions": {"train": 0.5, "validation": 0.1, "test": 0.2, "history": 0.2},
    "primary_metric": "macro_f1",
    "transplant_threshold": 0.8,
    "min_history_records": 5,
    "recovery_threshold": 0.7,
}
CSV = "a,b,y\n" + "\n".join(f"{i},{i * 2},{i % 2}" for i in range(20)) + "\n"


def _run(config: dict) -> ScenarioConfigError:
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp)
        (data_dir / "scenario").mkdir()
        (data_dir / "scenario" / "tiny.csv").write_text(CSV)
        cfg_path = data_dir / "scenario_config.json"
        cfg_path.write_text(json.dumps(config))
        with pytest.raises(ScenarioConfigError) as info:
            load_scenario(cfg_path, data_dir)
        return info.value


def test_valid_config_loads():
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp)
        (data_dir / "scenario").mkdir()
        (data_dir / "scenario" / "tiny.csv").write_text(CSV)
        cfg_path = data_dir / "c.json"
        cfg_path.write_text(json.dumps(VALID))
        assert load_scenario(cfg_path, data_dir).config.dataset_id == "tiny"


@settings(max_examples=100)
@given(field=st.sampled_from(sorted(VALID)))
def test_missing_required_field_is_named(field):
    config = {k: v for k, v in VALID.items() if k != field}
    assert _run(config).field_name == field


@settings(max_examples=100)
@given(
    delta=st.floats(min_value=0.001, max_value=5.0),
    sign=st.sampled_from([-1, 1]),
    key=st.sampled_from(list(VALID["split_proportions"])),
)
def test_proportions_not_summing_to_one_are_rejected(delta, sign, key):
    props = dict(VALID["split_proportions"])
    props[key] += sign * delta
    config = {**VALID, "split_proportions": props}
    assert _run(config).field_name == "split_proportions"
