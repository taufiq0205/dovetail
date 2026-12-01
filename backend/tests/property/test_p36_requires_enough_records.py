# Feature: dovetail-mvp, Property 36: Reconstruction requires enough records
"""Validates: Requirements 13.8"""
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.history import HistoryRecord
from dovetail.domain.organs import OrganMetadata
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.reconstruction import (
    ReconstructionPreconditionError, ReconstructionTrainer)

FAILED = OrganMetadata(
    organ_id="o", version=1, model_family="random_forest", feature_schema=["a"],
    class_ordering=["x", "y"], artifact_location="", availability="unavailable")


class _Registry:
    def __init__(self) -> None:
        self.registered: list[object] = []

    def get_meta(self, organ_id, version):
        return FAILED

    def register(self, estimator, meta):
        self.registered.append(estimator)
        return meta


class _History:
    def __init__(self, n: int) -> None:
        self._n = n

    def read_for_organ(self, organ_id, version):
        return [HistoryRecord("r", "v", "n", "o", 1, i, {"a": float(i)}, "x")
                for i in range(self._n)]


def _scenario(required: int) -> Scenario:
    cfg = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=["a"], label_column="l",
        random_seed=0, split_proportions={"train": 1.0}, primary_metric="accuracy",
        transplant_threshold=0.5, min_history_records=required, recovery_threshold=0.5)
    return Scenario(cfg, {"train": pd.DataFrame()})


@settings(max_examples=100)
@given(required=st.integers(min_value=1, max_value=200), data=st.data())
def test_too_few_records_raises_and_registers_nothing(required, data):
    available = data.draw(st.integers(min_value=0, max_value=required - 1))
    registry, events = _Registry(), []
    trainer = ReconstructionTrainer(registry, _History(available), events.append)

    with pytest.raises(ReconstructionPreconditionError) as exc:
        trainer.reconstruct("o", 1, _scenario(required))

    assert exc.value.available == available
    assert exc.value.required == required
    assert str(available) in str(exc.value) and str(required) in str(exc.value)
    assert registry.registered == []
