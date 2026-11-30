"""Validates: Requirements 1.6, 11.6."""
from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.registry import ModelRegistry
from dovetail.services.trainer import Trainer


def test_candidate_differs_and_is_permuted(tmp_data_dir):
    scenario = load_scenario(tmp_data_dir / "scenario" / "scenario_config.json", tmp_data_dir)
    registry = ModelRegistry(tmp_data_dir)
    meta = Trainer(registry).train_transplant_candidate(scenario, "randforest")
    cols = list(scenario.config.feature_columns)
    assert meta.organ_id.startswith("candidate-")
    assert meta.model_family != "random_forest"
    assert meta.feature_schema != cols and sorted(meta.feature_schema) == sorted(cols)
    assert registry.get_meta(meta.organ_id, meta.version).availability == "available"
