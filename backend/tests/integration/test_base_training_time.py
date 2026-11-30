"""Validates: Requirements 2.6. Timed budget on the real Dry Bean scenario."""
import time

import pytest

from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.registry import ModelRegistry
from dovetail.services.trainer import Trainer

BUDGET_SECONDS = 120


@pytest.mark.integration
def test_base_training_within_budget(tmp_data_dir):
    scenario = load_scenario(tmp_data_dir / "scenario" / "scenario_config.json", tmp_data_dir)
    registry = ModelRegistry(tmp_data_dir)

    start = time.perf_counter()
    Trainer(registry).train_base_organs(scenario)
    elapsed = time.perf_counter() - start
    print(f"base training took {elapsed:.2f}s")

    assert elapsed <= BUDGET_SECONDS
    assert {m.organ_id for m in registry.list_organs()} >= {"logreg", "randforest", "histgb"}
