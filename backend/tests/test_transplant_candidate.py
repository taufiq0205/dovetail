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




def test_candidate_replay_is_reproducible(tmp_data_dir, tmp_path):
    """Validates: Requirements 9.2."""
    import numpy as np
    scenario = load_scenario(tmp_data_dir / "scenario" / "scenario_config.json", tmp_data_dir)
    regs = [ModelRegistry(tmp_path / n) for n in ("a", "b")]
    metas = [Trainer(r).train_transplant_candidate(scenario, "randforest") for r in regs]
    assert metas[0].feature_schema == metas[1].feature_schema
    test = scenario.splits["test"]
    X = test[metas[0].feature_schema]
    p = [r.load_estimator(m.organ_id, m.version).predict_proba(X) for r, m in zip(regs, metas)]
    assert np.array_equal(p[0], p[1])


def test_student_replay_is_reproducible(tmp_path):
    """Validates: Requirements 9.2."""
    import numpy as np
    import pandas as pd
    from test_reconstruction_trainer import (
        FAILED, FEATURES, ORDER, _History, _records, _scenario)
    from dovetail.domain.organs import OrganMetadata
    from dovetail.services.reconstruction import ReconstructionTrainer

    X = pd.DataFrame([[0.5, 0.5], [1.5, 0.2], [2.5, 0.9], [1.0, 0.1]], columns=FEATURES)
    probas = []
    for name in ("a", "b"):
        reg = ModelRegistry(tmp_path / name)
        meta = reg.register({"dummy": 1}, OrganMetadata(
            organ_id=FAILED, version=0, model_family="random_forest", feature_schema=FEATURES,
            class_ordering=ORDER, artifact_location="", availability="available"))
        reg.set_availability(meta.organ_id, meta.version, "unavailable")
        out = ReconstructionTrainer(reg, _History(_records()), lambda e: None).reconstruct(
            FAILED, meta.version, _scenario())
        probas.append(reg.load_estimator(out.organ_id, out.organ_version).predict_proba(X))
    assert np.array_equal(probas[0], probas[1])
