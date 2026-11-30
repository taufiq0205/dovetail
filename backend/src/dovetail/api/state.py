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
from dovetail.services.executor import Executor
from dovetail.services.registry import ModelRegistry


@dataclass
class AppState:
    data_dir: Path
    registry: ModelRegistry
    executor: Executor
    revisions: RevisionStore
    history: HistoryStore
    bus: EventBus
    scenario: Scenario | None = None
    active_revision_id: str | None = None
    last_working_revision_id: str | None = None
    baseline_revision_id: str | None = None
    baseline_run_id: str | None = None
    run_results: dict[str, RunResult] = field(default_factory=dict)
    run_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @classmethod
    def create(cls, data_dir: Path) -> "AppState":
        registry = ModelRegistry(data_dir)
        history = HistoryStore(data_dir / "history.sqlite")
        return cls(
            data_dir=data_dir, registry=registry,
            executor=Executor(registry, history),
            revisions=RevisionStore(data_dir), history=history, bus=EventBus(),
        )

    def require_scenario(self) -> Scenario:
        if self.scenario is None:
            raise HTTPException(409, "No scenario loaded; call POST /scenario/load first")
        return self.scenario


def get_state(request: Request) -> AppState:
    return request.app.state.dovetail
