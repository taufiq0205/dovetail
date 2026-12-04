"""Process-wide mutable state shared by the routers."""
import asyncio
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import HTTPException, Request

from dovetail.api.events import EventBus
from dovetail.domain.run import RunResult
from dovetail.domain.scenario import Scenario
from dovetail.infra.history_store import HistoryStore
from dovetail.infra.revision_store import RevisionStore
from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.executor import Executor
from dovetail.services.failure_injector import FailureInjector
from dovetail.services.reconstruction import ReconstructionOutcome
from dovetail.services.registry import ModelRegistry


CUSTOM_DIR = "custom"  # <data_dir>/custom/scenario/ holds an uploaded dataset; scenario/ stays bundled


@dataclass
class StoredReconstruction:
    """A trained student plus the failed organ it replaces, kept until activation."""
    outcome: ReconstructionOutcome
    failed_organ_id: str
    failed_version: int


@dataclass
class AppState:
    data_dir: Path
    registry: ModelRegistry
    executor: Executor
    injector: FailureInjector
    revisions: RevisionStore
    history: HistoryStore
    bus: EventBus
    scenario: Scenario | None = None
    active_revision_id: str | None = None
    last_working_revision_id: str | None = None
    baseline_revision_id: str | None = None
    baseline_run_id: str | None = None
    degraded_revision_id: str | None = None  # start point for transplant/reconstruction
    degraded_run_id: str | None = None
    transplanted_revision_id: str | None = None
    transplanted_run_id: str | None = None
    reconstructed_revision_id: str | None = None
    reconstructed_run_id: str | None = None
    demo_revision_id: str | None = None  # the Demo_Sequence's baseline revision (R19.4)
    reconstructions: dict[str, StoredReconstruction] = field(default_factory=dict)
    last_reconstruction_id: str | None = None
    recovering_node_id: str | None = None  # Recovering until its first successful run (R12.5)
    run_results: dict[str, RunResult] = field(default_factory=dict)
    demo_completed: list[str] = field(default_factory=list)
    failure_injected_at: str | None = None
    repair_started_from: dict[str, str] = field(default_factory=dict)
    distillation: dict | None = None
    run_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    # Folder whose `scenario/` subfolder holds the active dataset: data_dir (bundled) or data_dir/custom.
    scenario_root: Path | None = None

    def __post_init__(self) -> None:
        if self.scenario_root is None:
            self.scenario_root = self.data_dir

    def ensure_scenario(self) -> Scenario:
        """Load the active scenario once; swapping datasets resets it to None."""
        if self.scenario is None:
            self.scenario = load_scenario(
                self.scenario_root / "scenario" / "scenario_config.json", self.scenario_root)
        return self.scenario

    @classmethod
    def create(cls, data_dir: Path) -> "AppState":
        registry = ModelRegistry(data_dir)
        history = HistoryStore(data_dir / "history.sqlite")
        bus = EventBus()
        holder: dict[str, AppState] = {}
        injector = FailureInjector(
            data_dir, registry, bus,
            lambda: holder["s"].active_revision_id or "",
        )
        custom = data_dir / CUSTOM_DIR  # an uploaded dataset survives restarts, with its organs
        has_custom = (custom / "scenario" / "scenario_config.json").is_file()
        holder["s"] = cls(
            data_dir=data_dir, registry=registry, injector=injector,
            executor=Executor(registry, history, injector),
            revisions=RevisionStore(data_dir), history=history, bus=bus,
            scenario_root=custom if has_custom else data_dir,
        )
        return holder["s"]

    def organ_for_node(self, node_id: str):
        """(organ_id, organ_version) of an Organ_Node in the active revision, else None."""
        if self.active_revision_id is None:
            return None
        for n in self.revisions.get(self.active_revision_id).nodes:
            if n.node_id == node_id and n.kind == "Organ_Node":
                return n.organ_id, n.organ_version
        return None

    def require_scenario(self) -> Scenario:
        if self.scenario is None:
            raise HTTPException(409, "No scenario loaded; call POST /scenario/load first")
        return self.scenario


def get_state(request: Request) -> AppState:
    return request.app.state.dovetail
