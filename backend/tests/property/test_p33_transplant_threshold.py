# Feature: dovetail-mvp, Property 33: Transplant activation follows the threshold
"""**Validates: Requirements 12.2, 12.3**"""
import shutil
import sys
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.graph import parse_graph_spec
from dovetail.domain.run import GraphRevision
from dovetail.infra.revision_store import RevisionStore
from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.registry import ModelRegistry
from dovetail.services.trainer import Trainer
from dovetail.services.transplant import TransplantService, decide_transplant
from dovetail.settings import WORKSPACE_ROOT

sys.path.insert(0, str(Path(__file__).parents[1]))
from test_api_app import _three_organ_graph  # noqa: E402

unit = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)


class _FixedScoreService(TransplantService):
    """Real check/registry/revisions; only the validation score is injected."""

    score = 0.0

    def evaluate(self, candidate, adapter, scenario) -> float:
        return self.score


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    data = tmp_path_factory.mktemp("p33") / "data"
    data.mkdir()
    shutil.copytree(WORKSPACE_ROOT / "data" / "scenario", data / "scenario")
    scenario = load_scenario(data / "scenario" / "scenario_config.json", data)
    registry = ModelRegistry(data)
    trainer = Trainer(registry)
    base = {m.organ_id: m.version for m in trainer.train_base_organs(scenario)}
    cand = trainer.train_transplant_candidate(scenario, "randforest")
    revisions = RevisionStore(data)
    rid = revisions.add(parse_graph_spec(_three_organ_graph(base)))
    rev = GraphRevision(revision_id=rid, spec=revisions.get(rid))
    return scenario, registry, revisions, rev, cand


@settings(max_examples=200)
@given(score=unit, threshold=unit)
def test_decide_transplant_is_score_ge_threshold(score, threshold):
    assert decide_transplant(score, threshold) == (score >= threshold)


@settings(max_examples=100, deadline=None)
@given(score=unit, threshold=unit)
def test_transplant_activates_only_at_or_above_threshold(env, score, threshold):
    scenario, registry, revisions, rev, cand = env
    activated: list[str] = []
    svc = _FixedScoreService(registry, revisions, lambda e: None, activated.append)
    svc.score = score
    scenario.config.transplant_threshold = threshold
    before = revisions.list_ids()

    out = svc.transplant(cand, "randforest", rev, scenario)

    assert out.score == score and out.threshold == threshold
    after = revisions.list_ids()
    if score >= threshold:
        assert out.activated and len(after) == len(before) + 1
        assert activated == [out.revision_id] == [after[-1]]
    else:
        assert not out.activated and out.revision_id is None
        assert activated == [] and after == before
