import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from dovetail.domain.scenario import ScenarioConfigError, partition_rows
from dovetail.infra.scenario_loader import load_scenario
from dovetail.settings import WORKSPACE_ROOT

CONFIG = WORKSPACE_ROOT / "data" / "scenario" / "scenario_config.json"


@given(st.integers(1, 2000), st.integers(0, 2**31))
def test_partition_disjoint_complete_deterministic(n, seed):
    props = {"train": 0.5, "validation": 0.1, "test": 0.2, "history": 0.2}
    a = partition_rows(n, props, seed)
    b = partition_rows(n, props, seed)
    allidx = sorted(i for v in a.values() for i in v)
    assert allidx == list(range(n))
    assert all((a[k] == b[k]).all() for k in a)


def test_load_scenario_keeps_row_index(tmp_data_dir):
    sc = load_scenario(CONFIG, tmp_data_dir)
    idx = [i for df in sc.splits.values() for i in df.index]
    assert len(idx) == len(set(idx)) == sum(len(d) for d in sc.splits.values())
    assert sc.splits["train"].index.max() > len(sc.splits["train"])


def _write(tmp_path, **changes):
    raw = json.loads(CONFIG.read_text())
    for k, v in changes.items():
        if v is None:
            raw.pop(k)
        else:
            raw[k] = v
    p = tmp_path / "c.json"
    p.write_text(json.dumps(raw))
    return p


@pytest.mark.parametrize(
    "field", ["dataset_id", "random_seed", "primary_metric", "recovery_threshold"]
)
def test_missing_field_named(tmp_path, tmp_data_dir, field):
    with pytest.raises(ScenarioConfigError) as e:
        load_scenario(_write(tmp_path, **{field: None}), tmp_data_dir)
    assert e.value.field_name == field


def test_bad_proportions(tmp_path, tmp_data_dir):
    bad = {"train": 0.5, "validation": 0.1, "test": 0.2, "history": 0.3}
    with pytest.raises(ScenarioConfigError) as e:
        load_scenario(_write(tmp_path, split_proportions=bad), tmp_data_dir)
    assert e.value.field_name == "split_proportions"
