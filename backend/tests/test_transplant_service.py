"""Validates: Requirements 11.1, 11.2, 11.3, 12.1, 12.2, 12.3, 16.1."""
import pytest

from dovetail.domain.adapter import IncompatibleCandidateError
from dovetail.domain.graph import parse_graph_spec
from dovetail.domain.run import GraphRevision
from dovetail.infra.revision_store import RevisionStore
from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.registry import ModelRegistry
from dovetail.services.trainer import Trainer
from dovetail.services.transplant import TransplantService, decide_transplant
from test_api_app import _three_organ_graph


def test_decide_transplant_boundary():
    assert decide_transplant(0.8, 0.8) and not decide_transplant(0.79, 0.8)


@pytest.fixture
def env(tmp_data_dir):
    scenario = load_scenario(tmp_data_dir / "scenario" / "scenario_config.json", tmp_data_dir)
    registry = ModelRegistry(tmp_data_dir)
    trainer = Trainer(registry)
    base = {m.organ_id: m.version for m in trainer.train_base_organs(scenario)}
    cand = trainer.train_transplant_candidate(scenario, "randforest")
    revisions = RevisionStore(tmp_data_dir)
    rid = revisions.add(parse_graph_spec(_three_organ_graph(base)))
    rev = GraphRevision(revision_id=rid, spec=revisions.get(rid))
    events, activated = [], []
    svc = TransplantService(registry, revisions, events.append, activated.append)
    return svc, scenario, registry, revisions, rev, cand, events, activated


def test_transplant_activates_and_registers_adapted_organ(env):
    svc, scenario, registry, revisions, rev, cand, events, activated = env
    out = svc.transplant(cand, "randforest", rev, scenario)
    assert out.activated and out.score >= out.threshold
    assert activated == [out.revision_id] != [rev.revision_id]
    meta = registry.get_meta(out.organ_id, out.organ_version)
    assert meta.feature_schema == list(scenario.config.feature_columns)
    node = next(n for n in revisions.get(out.revision_id).nodes if n.node_id == "randforest")
    assert (node.organ_id, node.organ_version) == (out.organ_id, out.organ_version)
    assert registry.load_estimator(out.organ_id, out.organ_version).predict_proba(
        scenario.splits["validation"][meta.feature_schema]).shape[0] > 0
    steps = [e.payload["step"] for e in events if e.event_type == "transplant_step"]
    assert steps == ["check", "evaluate", "activate"]


def test_below_threshold_leaves_active_unchanged(env):
    svc, scenario, _, revisions, rev, cand, events, activated = env
    scenario.config.transplant_threshold = 1.01
    n_before = len(revisions.list_ids())
    out = svc.transplant(cand, "randforest", rev, scenario)
    assert not out.activated and out.threshold == 1.01 and 0 <= out.score <= 1
    assert activated == [] and len(revisions.list_ids()) == n_before
    assert events[-1].payload["activated"] is False


def test_incompatible_candidate_rejected(env):
    svc, scenario, _, _, rev, cand, _, _ = env
    bad = cand.model_copy(update={"feature_schema": cand.feature_schema[1:] + ["zzz"]})
    report = svc.check(bad, "randforest", rev)
    assert not report.compatible and "zzz" in report.missing_features
    with pytest.raises(IncompatibleCandidateError):
        svc.transplant(bad, "randforest", rev, scenario)
