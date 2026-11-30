"""In-memory test doubles for the domain layer."""

from dataclasses import dataclass

FEATURE_SCHEMA = ["f0", "f1", "f2"]
CLASS_ORDERING = ["0", "1"]


@dataclass(frozen=True)
class FakeEntry:
    feature_schema: list[str]
    class_ordering: list[str]


class FakeRegistry:
    """RegistrySnapshot backed by a dict keyed by (organ_id, version)."""

    def __init__(self, entries: dict[tuple[str, int], FakeEntry] | None = None) -> None:
        self.entries = dict(entries or {})

    def add(self, organ_id: str, version: int, feature_schema, class_ordering) -> None:
        self.entries[(organ_id, version)] = FakeEntry(
            list(feature_schema), list(class_ordering)
        )

    def lookup(self, organ_id: str, version: int) -> FakeEntry | None:
        return self.entries.get((organ_id, version))


def default_registry(max_organs: int = 4) -> FakeRegistry:
    """`organ_0..organ_{n-1}` v1 match FEATURE_SCHEMA; `stale_organ` v1 does not."""
    reg = FakeRegistry()
    for i in range(max_organs):
        reg.add(f"organ_{i}", 1, FEATURE_SCHEMA, CLASS_ORDERING)
    reg.add("stale_organ", 1, FEATURE_SCHEMA[::-1] + ["extra"], CLASS_ORDERING)
    return reg
