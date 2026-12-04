"""Failure_Injector: disables nodes and quarantines organ artifacts (R8.1, R8.2, R8.4, 19.4)."""
import shutil
from collections.abc import Callable
from pathlib import Path

from dovetail.domain.events import RunEvent, make_event
from dovetail.domain.run import EventEmitter
from dovetail.services.registry import ModelRegistry


class FailureInjector:
    def __init__(self, data_dir: Path, registry: ModelRegistry, emit: EventEmitter,
                 revision_id: Callable[[], str]) -> None:
        self._data_dir = Path(data_dir)
        self._registry = registry
        self._emit = emit
        self._revision_id = revision_id
        self._disabled: set[str] = set()

    def is_disabled(self, node_id: str) -> bool:
        return node_id in self._disabled

    def clear(self) -> None:
        self._disabled.clear()

    def disabled_nodes(self) -> frozenset[str]:
        return frozenset(self._disabled)

    def disable_node(self, node_id: str, organ_id: str | None = None) -> str:
        self._disabled.add(node_id)
        return self._announce("disable_node", [node_id], organ_id, None).timestamp

    def restore_node(self, node_id: str, organ_id: str | None = None) -> None:
        self._disabled.discard(node_id)
        self._announce("restore_node", [node_id], organ_id, None)

    def make_artifact_unavailable(self, organ_id: str, version: int,
                                  node_id: str | None = None) -> None:
        meta = self._registry.get_meta(organ_id, version)
        src = self._data_dir / meta.artifact_location
        dst = self._quarantine_path(organ_id, version)
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(src, dst)
        self._registry.set_availability(organ_id, version, "unavailable")
        self._announce("make_artifact_unavailable", [node_id] if node_id else [],
                       organ_id, version)

    def restore_artifact(self, organ_id: str, version: int,
                         node_id: str | None = None) -> None:
        meta = self._registry.get_meta(organ_id, version)
        src = self._quarantine_path(organ_id, version)
        dst = self._data_dir / meta.artifact_location
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(src, dst)
        self._registry.set_availability(organ_id, version, "available")
        self._announce("restore_artifact", [node_id] if node_id else [],
                       organ_id, version)

    def _quarantine_path(self, organ_id: str, version: int) -> Path:
        return self._data_dir / "quarantine" / organ_id / str(version) / "model.joblib"

    def _announce(self, action: str, node_ids: list[str], organ_id: str | None,
                  version: int | None) -> RunEvent:
        event = make_event(
            "injection", self._revision_id(), None, node_ids,
            {"action": action, "organ_id": organ_id, "organ_version": version},
        )
        self._emit(event)
        return event
