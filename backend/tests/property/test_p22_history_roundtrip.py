# Feature: dovetail-mvp, Property 22: Inference history storage round-trip
"""**Validates: Requirements 7.1, 7.2, 7.3**"""
import math
from dataclasses import replace

from hypothesis import given, settings, strategies as st

from dovetail.domain.history import HistoryRecord
from dovetail.infra.history_store import HistoryStore

_text = st.text(min_size=1, max_size=12)
_float = st.floats(allow_nan=False, allow_infinity=False)


@st.composite
def records(draw):
    has_proba = draw(st.booleans())
    n = draw(st.integers(1, 5))
    return HistoryRecord(
        run_id=draw(_text), revision_id=draw(_text), node_id=draw(_text),
        organ_id=draw(_text), organ_version=draw(st.integers(1, 1000)),
        row_index=draw(st.integers(0, 10_000)),
        inputs=draw(st.dictionaries(_text, _float, min_size=1, max_size=6)),
        predicted_class=draw(_text),
        proba=draw(st.lists(_float, min_size=n, max_size=n)) if has_proba else None,
        class_ordering=draw(st.lists(_text, min_size=n, max_size=n, unique=True))
        if has_proba else None,
    )


def _close(a, b):
    return len(a) == len(b) and all(math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-12) for x, y in zip(a, b))


@settings(max_examples=100, deadline=None)
@given(recs=st.lists(records(), min_size=1, max_size=5))
def test_history_roundtrip(recs):
    recs = [replace(r, run_id=f"{i}-{r.run_id}") for i, r in enumerate(recs)]  # unique run per record
    store = HistoryStore(":memory:")
    try:
        store.append_many(recs)
        for r in recs:
            (g,) = store.read_for_run(r.run_id)
            assert g == r  # exact: json float repr round-trips
            assert (g.proba is None) == (r.proba is None)
            if r.proba is not None:
                assert _close(g.proba, r.proba)
            assert g.class_ordering == r.class_ordering
            assert r in store.read_for_organ(r.organ_id, r.organ_version)
    finally:
        store.close()
