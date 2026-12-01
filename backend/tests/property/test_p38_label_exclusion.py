# Feature: dovetail-mvp, Property 38: Student training excludes scenario labels
"""**Validates: Requirements 13.7**"""

from unittest.mock import patch

import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st
from sklearn.ensemble import RandomForestClassifier

from dovetail.domain.history import HistoryRecord
from dovetail.domain.organs import OrganMetadata
from dovetail.domain.reconstruction import partition_history
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.reconstruction import ReconstructionTrainer

CLASSES = ["a", "b", "c"]
FEATURES = ["x0", "x1"]
SCENARIO_LABELS = ["SCEN_0", "SCEN_1"]  # disjoint from every recorded class


class _FakeRegistry:
    def __init__(self, failed: OrganMetadata) -> None:
        self._failed = failed

    def get_meta(self, organ_id, version):
        return self._failed

    def register(self, estimator, meta):
        return meta.model_copy(update={"version": 1})


class _History:
    def __init__(self, records):
        self._records = records

    def read_for_organ(self, organ_id, version):
        return self._records


@st.composite
def case_st(draw):
    n = draw(st.integers(10, 40))
    soft = draw(st.booleans())
    records = []
    for i in range(n):
        proba = None
        if soft:
            raw = draw(st.lists(st.floats(0.01, 1.0), min_size=3, max_size=3))
            proba = [p / sum(raw) for p in raw]
            pred = CLASSES[int(np.argmax(proba))]
        else:
            pred = draw(st.sampled_from(CLASSES))
        records.append(
            HistoryRecord(
                run_id="r", revision_id="v", node_id="n", organ_id="o",
                organ_version=1, row_index=i,
                inputs={f: draw(st.floats(-5, 5)) for f in FEATURES},
                predicted_class=pred, proba=proba,
                class_ordering=list(CLASSES) if soft else None,
            )
        )
    seed = draw(st.integers(0, 1000))
    return records, seed


@settings(max_examples=100, deadline=None)
@given(case=case_st())
def test_student_fit_uses_only_recorded_outputs(case):
    records, seed = case
    failed = OrganMetadata(
        organ_id="o", version=1, model_family="random_forest",
        feature_schema=FEATURES, class_ordering=CLASSES,
        artifact_location="", availability="unavailable",
    )
    config = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURES,
        label_column="label", random_seed=seed,
        split_proportions={"train": 0.4, "validation": 0.2, "test": 0.2, "history": 0.2},
        primary_metric="accuracy", transplant_threshold=0.5,
        min_history_records=1, recovery_threshold=0.5,
    )
    # Scenario labels never coincide with a recorded prediction.
    frame = pd.DataFrame({
        **{f: [r.inputs[f] for r in records] for f in FEATURES},
        "label": [SCENARIO_LABELS[i % 2] for i in range(len(records))],
    })
    scenario = Scenario(config=config, splits={"history": frame})

    calls = []
    real_fit = RandomForestClassifier.fit

    def spy(self, X, y, sample_weight=None):
        calls.append((X.copy(), list(y), sample_weight))
        return real_fit(self, X, y, sample_weight=sample_weight)

    trainer = ReconstructionTrainer(_FakeRegistry(failed), _History(records), lambda e: None)
    with patch.object(RandomForestClassifier, "fit", spy):
        trainer.reconstruct("o", 1, scenario)

    assert len(calls) == 1
    X, y, weight = calls[0]
    train, _ = partition_history(records, seed, 0.2)

    assert not set(y) & set(SCENARIO_LABELS)
    assert "label" not in X.columns
    if records[0].proba is None:
        assert y == [r.predicted_class for r in train]
        assert weight is None
    else:
        assert y == [c for _ in train for c in CLASSES]
        np.testing.assert_allclose(weight, [p for r in train for p in r.proba])
