"""DemoRunner: step order, reset, rerun reproducibility, and stop on a failed check (R19.1, R19.3-19.5)."""
import pytest

from dovetail.api.state import AppState
from dovetail.services.demo import STEPS, DemoCheckFailure, DemoRunner

pytestmark = pytest.mark.integration


def test_sequence_reset_and_rerun(tmp_data_dir):
    state = AppState.create(tmp_data_dir)
    runner = DemoRunner(state)
    first = runner.run()
    assert [r.step for r in first] == list(STEPS)
    assert all(r.revision_id for r in first)
    assert first[4].detail["gap_recovery"] is not None
    runner.reset()
    assert state.active_revision_id == state.demo_revision_id
    assert not state.injector.disabled_nodes()
    assert state.registry.get_meta("logreg", 1).availability == "available"
    second = DemoRunner(state).run()
    assert [r.primary_metric for r in second] == [r.primary_metric for r in first]


def test_stops_with_failed_check(tmp_data_dir):
    state = AppState.create(tmp_data_dir)
    runner = DemoRunner(state)
    runner._prepare()
    state.scenario.config.transplant_threshold = 1.1  # unreachable
    seen = []
    runner._on_step = seen.append
    with pytest.raises(DemoCheckFailure) as exc:
        runner.run()
    assert exc.value.step == "transplant" and exc.value.threshold == 1.1
    assert [r.step for r in seen] == ["baseline", "failure", "fallback"]
