# Feature: dovetail-mvp, Property 28: Last working revision tracks only clean runs
"""**Validates: Requirements 10.1**"""
from functools import reduce

from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.revisions import next_last_working
from dovetail.domain.run import Prediction, RunResult, VitalSigns

ROWS = 4


def _result(rev: str, kind: str) -> RunResult:
    n = ROWS - 1 if kind == "partial" else ROWS
    preds = [Prediction(row_index=i, predicted_class="a") for i in range(n)]
    return RunResult(
        run_id=f"run-{rev}",
        revision_id=rev,
        split="test",
        predictions=preds,
        vital_signs=VitalSigns(
            primary_metric=None,
            mean_confidence=0.0,
            total_latency_ms=0.0,
            per_node_latency_ms={},
            completed_predictions=n,
            peak_memory_bytes=0,
        ),
        executed_node_ids=[],
        degraded=kind == "degraded",
        failed_node_ids=["n1"] if kind == "failed" else [],
    )


runs = st.lists(
    st.tuples(st.uuids().map(str), st.sampled_from(["clean", "degraded", "failed", "partial"])),
    max_size=20,
)


@settings(max_examples=200)
@given(initial=st.one_of(st.none(), st.just("initial")), seq=runs)
def test_last_working_tracks_only_clean_runs(initial, seq):
    results = [_result(rev, kind) for rev, kind in seq]
    folded = reduce(lambda cur, r: next_last_working(cur, r, ROWS), results, initial)

    clean = [rev for rev, kind in seq if kind == "clean"]
    assert folded == (clean[-1] if clean else initial)
