# Feature: dovetail-mvp, Property 35: Reconstruction requires an unavailable artifact
"""Validates: Requirements 13.2"""
from types import SimpleNamespace

import pytest
from hypothesis import given, settings, strategies as st

from dovetail.services.reconstruction import (
    ReconstructionPreconditionError, ReconstructionTrainer)


class _Registry:
    def __init__(self, meta):
        self._meta = meta
        self.registered = []

    def get_meta(self, organ_id, version):
        return self._meta

    def register(self, estimator, meta):
        self.registered.append((estimator, meta))
        return meta


class _History:
    def __init__(self):
        self.reads = 0

    def read_for_organ(self, organ_id, version):
        self.reads += 1
        return []


@settings(max_examples=100, deadline=None)
@given(organ_id=st.text(alphabet="abcdefgh-", min_size=1, max_size=8),
       version=st.integers(1, 50),
       min_records=st.integers(0, 500),
       seed=st.integers(0, 10_000))
def test_available_organ_refuses_reconstruction(organ_id, version, min_records, seed):
    meta = SimpleNamespace(organ_id=organ_id, version=version, availability="available",
                           feature_schema=["f"], class_ordering=["a", "b"])
    registry, history, events = _Registry(meta), _History(), []
    scenario = SimpleNamespace(config=SimpleNamespace(
        min_history_records=min_records, random_seed=seed))
    trainer = ReconstructionTrainer(registry, history, events.append)

    with pytest.raises(ReconstructionPreconditionError):
        trainer.reconstruct(organ_id, version, scenario)

    assert registry.registered == []
    assert history.reads == 0
