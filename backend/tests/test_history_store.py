import pytest
from hypothesis import given, strategies as st

from dovetail.domain.history import HistoryRecord
from dovetail.infra.history_store import HistoryStore

fl = st.floats(allow_nan=False, allow_infinity=False)


def rec(**kw):
    base = dict(run_id="r", revision_id="v", node_id="n", organ_id="o",
                organ_version=1, row_index=0, inputs={"a": 0.1},
                predicted_class="x")
    return HistoryRecord(**{**base, **kw})


def test_reads_filter_and_nullable_proba():
    s = HistoryStore(":memory:")
    s.append_many([rec(), rec(run_id="r2", organ_version=2, proba=[0.5, 0.5],
                              class_ordering=["x", "y"])])
    assert s.read_for_run("r") == [rec()]
    got = s.read_for_organ("o", 2)
    assert got[0].proba == [0.5, 0.5] and got[0].class_ordering == ["x", "y"]


def test_append_many_is_atomic():
    s = HistoryStore(":memory:")
    with pytest.raises(Exception):
        s.append_many([rec(), rec(predicted_class=None)])
    assert s.read_for_run("r") == []


@given(st.dictionaries(st.text(min_size=1), fl, min_size=1),
       st.lists(fl, min_size=1, max_size=5))
def test_roundtrip_preserves_floats(inputs, proba):
    """Validates: Requirements 7.3"""
    s = HistoryStore(":memory:")
    r = rec(inputs=inputs, proba=proba, class_ordering=[str(i) for i in range(len(proba))])
    s.append_many([r])
    assert s.read_for_run("r") == [r]
