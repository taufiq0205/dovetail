"""Validates: Requirements 7.5 (history survives closing and reopening the file)."""
from dovetail.domain.history import HistoryRecord
from dovetail.infra.history_store import HistoryStore


def _rec(i: int, **kw) -> HistoryRecord:
    base = dict(run_id="r1", revision_id="v1", node_id="n", organ_id="o",
                organ_version=1, row_index=i, inputs={"a": 0.1 * i, "b": 1 / 3},
                predicted_class="x")
    return HistoryRecord(**{**base, **kw})


def test_records_survive_close_and_reopen(tmp_path):
    path = tmp_path / "history.sqlite"
    records = [
        _rec(0),
        _rec(1, proba=[0.25, 0.75], class_ordering=["x", "y"]),
        _rec(2, run_id="r2", organ_version=2),
    ]
    store = HistoryStore(path)
    store.append_many(records)
    store.close()

    reopened = HistoryStore(path)
    try:
        assert reopened.read_for_run("r1") == records[:2]
        assert reopened.read_for_organ("o", 2) == [records[2]]
    finally:
        reopened.close()
