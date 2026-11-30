"""Health detection and Fallback_Rule through the Executor (R9.1-9.5, 9.7)."""
import pytest

from dovetail.domain.run import GraphRevision
from dovetail.services.executor import Executor
from dovetail.services.health import NoSurvivingOrganError
from test_executor_bookkeeping import _two_organ_spec, env  # noqa: F401


class _Injector:
    def __init__(self, *disabled: str) -> None:
        self._d = set(disabled)

    def is_disabled(self, nid: str) -> bool:
        return nid in self._d


def _run(env, injector):
    executor, scenario = env
    events: list = []
    ex = Executor(executor._registry, injector=injector)
    rev = GraphRevision(revision_id="rev-1", spec=_two_organ_spec())
    return ex, rev, scenario, events


def test_disabled_organ_degrades_and_covers_all_rows(env):
    ex, rev, scenario, events = _run(env, _Injector("a"))
    result = ex.run(rev, scenario, "test", "r1", events.append)
    assert result.degraded and result.failed_node_ids == ["a"]
    assert len(result.predictions) == len(scenario.splits["test"])
    states = {(e.node_ids[0], e.payload["state"]) for e in events if e.event_type == "node_state"}
    assert {("a", "Failed"), ("comb", "Degraded"), ("out", "Degraded")} <= states
    health = [e for e in events if e.event_type == "health"]
    assert health[0].payload["reason"] == "disabled" and health[0].payload["organ_id"] == "organ_a"
    fb = next(e for e in health if e.payload.get("kind") == "fallback")
    assert fb.payload["failed_node_ids"] == ["a"] and fb.payload["surviving_node_ids"] == ["b"]


def test_unavailable_artifact_fails_node(env):
    executor, scenario = env
    executor._registry.set_availability("organ_b", 1, "unavailable")
    events: list = []
    result = executor.run(GraphRevision(revision_id="rev-1", spec=_two_organ_spec()),
                          scenario, "test", "r1", events.append)
    assert result.failed_node_ids == ["b"]
    assert next(e for e in events if e.event_type == "health").payload["reason"] \
        == "artifact_unavailable"


def test_no_survivor_raises_and_fails_output(env):
    ex, rev, scenario, events = _run(env, _Injector("a", "b"))
    with pytest.raises(NoSurvivingOrganError):
        ex.run(rev, scenario, "test", "r1", events.append)
    assert ("out", "Failed") in {(e.node_ids[0], e.payload.get("state"))
                                 for e in events if e.node_ids}
    assert events[-1].event_type == "run_completed" and "error" in events[-1].payload


def test_healthy_run_not_degraded(env):
    ex, rev, scenario, events = _run(env, _Injector())
    result = ex.run(rev, scenario, "test", "r1", events.append)
    assert not result.degraded and result.failed_node_ids == []
