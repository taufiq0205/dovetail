# Feature: dovetail-mvp, Property 29: All accepted revisions are retained
"""Validates: Requirements 10.3"""
import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.graph import print_graph_spec
from dovetail.infra.revision_store import RevisionStore
from strategies import graph_specs


@settings(max_examples=100, deadline=None)
@given(specs=st.lists(graph_specs(), min_size=1, max_size=6))
def test_all_accepted_revisions_are_retained(specs):
    with tempfile.TemporaryDirectory() as d:
        store = RevisionStore(Path(d))
        ids = []
        for i, spec in enumerate(specs):
            ids.append(store.add(spec))
            # Every earlier revision stays retrievable and unchanged.
            for rid, earlier in zip(ids, specs):
                assert print_graph_spec(store.get(rid)) == print_graph_spec(earlier)
            assert len(set(ids)) == len(ids)
        nums = [int(i[4:]) for i in ids]
        assert nums == sorted(nums) and len(set(nums)) == len(nums)
        assert store.list_ids() == ids
