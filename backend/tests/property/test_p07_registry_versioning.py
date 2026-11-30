# Feature: dovetail-mvp, Property 7: Registry versioning is monotonic and retentive
"""**Validates: Requirements 2.3**"""

import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.organs import OrganMetadata
from dovetail.services.registry import ModelRegistry

_name = st.text("abc", min_size=1, max_size=3)
_registration = st.tuples(
    st.sampled_from(["lr", "rf"]),
    st.lists(_name, min_size=1, max_size=3, unique=True),
    st.lists(_name, min_size=2, max_size=3, unique=True),
)


@settings(max_examples=100, deadline=None)
@given(regs=st.lists(_registration, min_size=1, max_size=6))
def test_versions_unique_increasing_and_retained(regs):
    with tempfile.TemporaryDirectory() as tmp:
        registry = ModelRegistry(Path(tmp))
        stored = []
        for family, features, classes in regs:
            meta = OrganMetadata(
                organ_id="organ",
                version=999,  # ignored by the registry
                model_family=family,
                feature_schema=features,
                class_ordering=classes,
                artifact_location="",
                availability="available",
            )
            stored.append(registry.register({"family": family}, meta))

        versions = [m.version for m in stored]
        assert versions == sorted(set(versions))
        assert all(b > a for a, b in zip(versions, versions[1:]))

        for saved in stored:
            got = registry.get_meta("organ", saved.version)
            assert got == saved
