# Feature: dovetail-mvp, Property 18: One prediction per input row
"""**Validates: Requirements 5.5**"""

from types import SimpleNamespace

import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.graph import EdgeSpec, GraphSpec, NodeContract
from dovetail.domain.run import GraphRevision
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.executor import Executor

FEATURES = ["f0", "f1"]
CLASSES = ["a", "b", "c"]


class _FakeEstimator:
    """Deterministic softmax over a fixed linear map of the features."""

    def __init__(self, weights: np.ndarray) -> None:
        self._w = weights

    def predict_proba(self, X):
        z = X.to_numpy(dtype=float) @ self._w
        e = np.exp(z - z.max(axis=1, keepdims=True))
        return e / e.sum(axis=1, keepdims=True)


class _FakeRegistry:
    def __init__(self, estimators: dict[str, _FakeEstimator]) -> None:
        self._est = estimators

    def get_meta(self, organ_id, version):
        return SimpleNamespace(feature_schema=FEATURES, class_ordering=CLASSES)

    def load_estimator(self, organ_id, version):
        return self._est[organ_id]


def _build(n_organs: int, use_combiner: bool) -> GraphSpec:
    node = lambda nid, kind, **kw: NodeContract(  # noqa: E731
        node_id=nid, kind=kind, inputs=[], outputs=[], **kw
    )
    nodes = [node("src", "Data_Source"), node("pre", "Preprocessor")]
    edges = [("src", "pre")]
    organs = [f"organ_{i}" for i in range(n_organs)]
    for o in organs:
        nodes.append(node(o, "Organ_Node", organ_id=o, organ_version=1))
        edges.append(("pre", o))
    nodes.append(node("out", "Output"))
    if use_combiner:
        nodes.append(node("comb", "Combiner"))
        edges += [(o, "comb") for o in organs] + [("comb", "out")]
    else:
        edges.append((organs[0], "out"))
    return GraphSpec(
        nodes=nodes,
        edges=[
            EdgeSpec(edge_id=f"e{i}", source_node=s, source_port="o", target_node=t, target_port="i")
            for i, (s, t) in enumerate(edges)
        ],
    )


@st.composite
def scenarios(draw):
    n_rows = draw(st.integers(1, 25))
    # Non-contiguous, unique original row indices, as produced by a real split.
    index = draw(st.lists(st.integers(0, 500), min_size=n_rows, max_size=n_rows, unique=True))
    vals = draw(
        st.lists(
            st.lists(st.floats(-3, 3), min_size=2, max_size=2), min_size=n_rows, max_size=n_rows
        )
    )
    frame = pd.DataFrame(vals, columns=FEATURES, index=index)
    if draw(st.booleans()):  # labeled or unlabeled split
        frame["y"] = draw(st.lists(st.sampled_from(CLASSES), min_size=n_rows, max_size=n_rows))
    n_organs = draw(st.integers(1, 3))
    weights = [
        np.array(draw(st.lists(st.lists(st.floats(-2, 2), min_size=3, max_size=3),
                               min_size=2, max_size=2)))
        for _ in range(n_organs)
    ]
    split = draw(st.sampled_from(["train", "validation", "test", "history"]))
    return frame, weights, split, draw(st.booleans())


@settings(max_examples=100, deadline=None)
@given(scenarios())
def test_one_prediction_per_input_row(case):
    frame, weights, split, use_combiner = case
    cfg = ScenarioConfig(
        dataset_id="d", dataset_file="d.csv", feature_columns=FEATURES, label_column="y",
        random_seed=0, split_proportions={"train": 0.25, "validation": 0.25, "test": 0.25,
                                          "history": 0.25},
        primary_metric="accuracy", transplant_threshold=0.0, min_history_records=1,
        recovery_threshold=0.0,
    )
    scenario = Scenario(config=cfg, splits={split: frame})
    registry = _FakeRegistry({f"organ_{i}": _FakeEstimator(w) for i, w in enumerate(weights)})
    revision = GraphRevision(revision_id="r1", spec=_build(len(weights), use_combiner))

    result = Executor(registry).run(revision, scenario, split, "run1", lambda _e: None)

    assert len(result.predictions) == len(frame)
    # Every input row covered exactly once.
    assert sorted(p.row_index for p in result.predictions) == sorted(frame.index)
    assert result.vital_signs.completed_predictions == len(frame)
