# Feature: dovetail-mvp, Property 34: Reconstruction trains only on the failed organ's own history
"""**Validates: Requirements 13.1**"""

import tempfile
from pathlib import Path
from unittest.mock import patch

from hypothesis import given, settings
from hypothesis import strategies as st
from sklearn.ensemble import RandomForestClassifier

from dovetail.domain.history import HistoryRecord
from dovetail.domain.organs import OrganMetadata
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.reconstruction import ReconstructionTrainer
from dovetail.services.registry import ModelRegistry

FEATURES = ["f0", "f1"]
CLASSES = ["a", "b"]
FAILED = ("organ-x", 1)


class InMemoryHistory:
    """Holds every organ's records; serves one organ id + version, and logs the requests."""

    def __init__(self, records: list[HistoryRecord]) -> None:
        self._records = records
        self.calls: list[tuple[str, int]] = []

    def read_for_organ(self, organ_id: str, version: int) -> list[HistoryRecord]:
        self.calls.append((organ_id, version))
        return [r for r in self._records
                if r.organ_id == organ_id and r.organ_version == version]


def _config() -> ScenarioConfig:
    return ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURES, label_column="y",
        random_seed=0, split_proportions={"train": 0.25, "validation": 0.25, "test": 0.25,
                                          "history": 0.25},
        primary_metric="accuracy", transplant_threshold=0.0, min_history_records=1,
        recovery_threshold=0.0,
    )


def _meta(organ_id: str) -> OrganMetadata:
    return OrganMetadata(
        organ_id=organ_id, version=0, model_family="random_forest",
        feature_schema=list(FEATURES), class_ordering=list(CLASSES),
        artifact_location="", availability="available")


@st.composite
def histories(draw):
    """Records of the failed organ plus other organs and other versions of the same organ.

    Each record's f0 is its unique index, so a fit row maps back to exactly one record.
    """
    owners = draw(st.lists(
        st.sampled_from([FAILED, ("organ-x", 2), ("organ-y", 1), ("organ-z", 1)]),
        min_size=0, max_size=40))
    owners = [FAILED] * draw(st.integers(5, 25)) + owners
    soft = draw(st.booleans())
    records = []
    for i, (organ_id, version) in enumerate(owners):
        p = draw(st.floats(0.0, 1.0))
        records.append(HistoryRecord(
            run_id="run", revision_id="rev", node_id="n", organ_id=organ_id,
            organ_version=version, row_index=i, inputs={"f0": float(i), "f1": p},
            predicted_class=CLASSES[int(p > 0.5)],
            proba=[1 - p, p] if soft else None, class_ordering=list(CLASSES) if soft else None))
    return records


@settings(max_examples=100, deadline=None)
@given(records=histories())
def test_training_rows_come_only_from_failed_organ_history(records):
    history = InMemoryHistory(records)
    own_ids = {float(r.row_index) for r in records
               if (r.organ_id, r.organ_version) == FAILED}
    fit_inputs = []
    real_fit = RandomForestClassifier.fit

    def spy(self, X, y, sample_weight=None):
        fit_inputs.append(X.copy())
        return real_fit(self, X, y, sample_weight=sample_weight)

    with tempfile.TemporaryDirectory() as tmp:
        registry = ModelRegistry(Path(tmp))
        failed = registry.register(object(), _meta(FAILED[0]))
        registry.set_availability(failed.organ_id, failed.version, "unavailable")
        trainer = ReconstructionTrainer(registry, history, lambda event: None)
        scenario = Scenario(config=_config(), splits={})
        with patch.object(RandomForestClassifier, "fit", spy):
            trainer.reconstruct(failed.organ_id, failed.version, scenario)

    assert history.calls == [(failed.organ_id, failed.version)]
    assert len(fit_inputs) == 1
    seen = set(fit_inputs[0]["f0"])
    assert seen and seen <= own_ids
