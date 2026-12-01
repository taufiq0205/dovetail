# Feature: dovetail-mvp, Property 37: Student training/holdout partition is disjoint and deterministic
"""**Validates: Requirements 13.3, 13.4**"""

from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.history import HistoryRecord
from dovetail.domain.reconstruction import partition_history


@st.composite
def records_st(draw):
    # Repeated row_index values model several runs over the same rows.
    rows = draw(st.lists(st.integers(0, 200), max_size=60))
    return [
        HistoryRecord(
            run_id=f"run{i}",
            revision_id="rev",
            node_id="n",
            organ_id="o",
            organ_version=1,
            row_index=row,
            inputs={"x": float(i)},
            predicted_class="a",
        )
        for i, row in enumerate(rows)
    ]


@settings(max_examples=100)
@given(
    records=records_st(),
    seed=st.integers(0, 2**32 - 1),
    fraction=st.floats(0.0, 1.0),
)
def test_partition_is_disjoint_covering_and_deterministic(records, seed, fraction):
    train, holdout = partition_history(records, seed, fraction)

    # Disjoint by row_index.
    assert {r.row_index for r in train}.isdisjoint({r.row_index for r in holdout})
    # Covers every record exactly once.
    assert len(train) + len(holdout) == len(records)
    assert sorted(map(id, train + holdout)) == sorted(map(id, records))
    # Same seed, same partition.
    assert partition_history(records, seed, fraction) == (train, holdout)
