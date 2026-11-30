"""Health_Monitor and Adaptive_Controller: failure detection and the Fallback_Rule (R9)."""
import logging

from dovetail.domain.events import make_event
from dovetail.domain.run import EventEmitter

log = logging.getLogger(__name__)


class NoSurvivingOrganError(Exception):
    """Raised when every organ upstream of the Combiner failed in a run (R9.5)."""

    def __init__(self, failed_node_ids: list[str]) -> None:
        super().__init__(f"No surviving organ; failed: {', '.join(failed_node_ids)}")
        self.failed_node_ids = failed_node_ids


class AdaptiveController:
    """Tracks failed nodes for one run and picks the outputs the Combiner may average."""

    def __init__(self) -> None:
        self._failed: list[str] = []

    def on_health(self, node_id: str) -> None:
        if node_id not in self._failed:
            self._failed.append(node_id)

    @property
    def failed_node_ids(self) -> list[str]:
        return list(self._failed)

    @property
    def degraded(self) -> bool:
        return bool(self._failed)

    def surviving(self, upstream: list[str]) -> list[str]:
        return [u for u in upstream if u not in self._failed]


class HealthMonitor:
    """Converts a disabled flag, an exception, or an unavailable artifact into Failed + health event."""

    def __init__(self, controller: AdaptiveController, emit: EventEmitter,
                 revision_id: str, run_id: str) -> None:
        self._controller = controller
        self._emit = emit
        self._revision_id = revision_id
        self._run_id = run_id

    def report_failure(self, node_id: str, organ_id: str | None, reason: str) -> None:
        self._emit(make_event("node_state", self._revision_id, self._run_id,
                              [node_id], {"state": "Failed"}))
        self._emit(make_event("health", self._revision_id, self._run_id, [node_id], {
            "node_id": node_id, "organ_id": organ_id, "reason": reason,
            "run_id": self._run_id,
        }))
        log.warning("node failed", extra={"run_id": self._run_id, "node_id": node_id,
                                          "organ_id": organ_id, "reason": reason})
        self._controller.on_health(node_id)
