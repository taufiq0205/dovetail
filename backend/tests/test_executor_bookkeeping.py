"""Executor bookkeeping: executed_node_ids and revision binding (R5.2, R5.3, R5.8)."""
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

from dovetail.domain.graph import EdgeSpec, GraphSpec, NodeContract, Port
from dovetail.domain.organs import OrganMetadata
from dovetail.domain.run import GraphRevision
from dovetail.domain.scenario import Scenario, ScenarioConfig
from dovetail.services.executor import Executor
from dovetail.services.registry import ModelRegistry

FEATURES = ["f0", "f1"]
CLASSES = ["0", "1"]


def _p(name: str, t: str) -> Port:
    return Port(name=name, port_type=t)


def _node(nid: str, kind: str, ins: list[Port], outs: list[Port], organ: str | None = None):
    return NodeContract(
        node_id=nid, kind=kind, inputs=ins, outputs=outs,
        organ_id=organ, organ_version=1 if organ else None,
    )


def _edge(i: int, src: str, sp: str, dst: str, dp: str) -> EdgeSpec:
    return EdgeSpec(edge_id=f"e{i}", source_node=src, source_port=sp,
                    target_node=dst, target_port=dp)


def _organ(nid: str):
    return _node(nid, "Organ_Node", [_p("in", "FeatureMatrix")],
                 [_p("proba", "ClassProbabilities")], organ=f"organ_{nid}")


def _head() -> tuple[list[NodeContract], list[EdgeSpec]]:
    nodes = [
        _node("src", "Data_Source", [], [_p("out", "TabularFrame")]),
        _node("pre", "Preprocessor", [_p("in", "TabularFrame")], [_p("out", "FeatureMatrix")]),
    ]
    return nodes, [_edge(0, "src", "out", "pre", "in")]


def _two_organ_spec() -> GraphSpec:
    nodes, edges = _head()
    nodes += [
        _organ("a"), _organ("b"),
        _node("comb", "Combiner", [_p("in", "ClassProbabilities")],
              [_p("out", "ClassProbabilities")]),
        _node("out", "Output", [_p("in", "ClassProbabilities")], []),
    ]
    edges += [
        _edge(1, "pre", "out", "a", "in"), _edge(2, "pre", "out", "b", "in"),
        _edge(3, "a", "proba", "comb", "in"), _edge(4, "b", "proba", "comb", "in"),
        _edge(5, "comb", "out", "out", "in"),
    ]
    return GraphSpec(nodes=nodes, edges=edges)


def _one_organ_spec() -> GraphSpec:
    nodes, edges = _head()
    nodes += [_organ("a"), _node("out", "Output", [_p("in", "ClassProbabilities")], [])]
    edges += [_edge(1, "pre", "out", "a", "in"), _edge(2, "a", "proba", "out", "in")]
    return GraphSpec(nodes=nodes, edges=edges)


@pytest.fixture
def env(tmp_path):
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.normal(size=(30, 2)), columns=FEATURES)
    y = (X["f0"] > 0).astype(int)
    registry = ModelRegistry(tmp_path)
    for nid in ("a", "b"):
        est = LogisticRegression().fit(X, y)
        registry.register(est, OrganMetadata(
            organ_id=f"organ_{nid}", version=1, model_family="logistic_regression",
            feature_schema=FEATURES, class_ordering=CLASSES,
            artifact_location="", availability="available",
        ))
    cfg = ScenarioConfig(
        dataset_id="t", dataset_file="t.csv", feature_columns=FEATURES, label_column="y",
        random_seed=0, split_proportions={"train": 0.5, "validation": 0.1, "test": 0.2,
                                          "history": 0.2},
        primary_metric="accuracy", transplant_threshold=0.0, min_history_records=1,
        recovery_threshold=0.0,
    )
    scenario = Scenario(config=cfg, splits={"test": X.assign(y=y)})
    return Executor(registry), scenario


def test_executed_node_ids_equals_reached_nodes(env):
    executor, scenario = env
    spec = _two_organ_spec()
    result = executor.run(GraphRevision(revision_id="rev-0001", spec=spec),
                          scenario, "test", "run-1", lambda e: None)
    assert set(result.executed_node_ids) == {n.node_id for n in spec.nodes}
    assert len(result.executed_node_ids) == len(spec.nodes)  # each node exactly once


def test_executed_node_ids_matches_running_events(env):
    executor, scenario = env
    running: list[str] = []

    def emit(ev):
        if ev.event_type == "node_state" and ev.payload["state"] == "Running":
            running.extend(ev.node_ids)

    result = executor.run(GraphRevision(revision_id="rev-0001", spec=_two_organ_spec()),
                          scenario, "test", "run-1", emit)
    assert result.executed_node_ids == running


def test_run_keeps_bound_revision_when_another_is_activated_mid_run(env):
    executor, scenario = env
    rev_a = GraphRevision(revision_id="rev-0001", spec=_two_organ_spec())
    rev_b = GraphRevision(revision_id="rev-0002", spec=_one_organ_spec())
    active = {"rev": rev_a}
    events = []

    def emit(ev):
        events.append(ev)
        if ev.event_type == "node_state" and ev.node_ids == ["pre"]:
            active["rev"] = rev_b  # activation happens while the run is in flight

    result = executor.run(active["rev"], scenario, "test", "run-1", emit)

    assert active["rev"] is rev_b  # the switch really happened mid-run
    assert result.revision_id == "rev-0001"
    assert set(result.executed_node_ids) == {n.node_id for n in rev_a.spec.nodes}
    assert {e.revision_id for e in events} == {"rev-0001"}

    # the next run, started after activation, uses the new revision
    nxt = executor.run(active["rev"], scenario, "test", "run-2", lambda e: None)
    assert nxt.revision_id == "rev-0002"
    assert set(nxt.executed_node_ids) == {n.node_id for n in rev_b.spec.nodes}
