"""Run and comparison routes (R5.2, R6, R15.1, R15.2)."""
import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from dovetail.api.state import AppState, get_state
from dovetail.domain.metrics import majority_class_baseline
from dovetail.domain.organs import ArtifactUnavailableError
from dovetail.domain.revisions import is_clean_run, next_last_working
from dovetail.domain.run import GraphRevision, RunResult

log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]


class RunRequest(BaseModel):
    split: Literal["train", "validation", "test", "history"] = "test"


@router.post("/runs", status_code=201)
async def start_run(state: State, req: RunRequest | None = None) -> RunResult:
    split = (req or RunRequest()).split
    scenario = state.require_scenario()
    if state.active_revision_id is None:
        raise HTTPException(409, "No active revision; activate one first")
    async with state.run_lock:  # one run at a time
        revision_id = state.active_revision_id  # bound for the whole run (R5.2)
        revision = GraphRevision(revision_id=revision_id, spec=state.revisions.get(revision_id))
        run_id = f"run-{len(state.run_results) + 1:04d}"
        try:
            # The executor emits run_started / run_completed through the bus.
            result = await run_in_threadpool(
                state.executor.run, revision, scenario, split, run_id, state.bus
            )
        except ArtifactUnavailableError as exc:
            raise HTTPException(409, str(exc)) from exc
        state.run_results[run_id] = result
        rows = len(scenario.splits[split])
        state.last_working_revision_id = next_last_working(
            state.last_working_revision_id, result, rows
        )
        if (split == "test" and state.baseline_revision_id is None
                and is_clean_run(result, rows)):
            state.baseline_revision_id, state.baseline_run_id = revision_id, run_id
    log.info("run completed", extra={"run_id": run_id, "revision_id": revision_id,
                                     "split": split})
    return result


@router.get("/runs/{run_id}")
async def get_run(run_id: str, state: State) -> RunResult:
    try:
        return state.run_results[run_id]
    except KeyError:
        raise HTTPException(404, f"Unknown run: {run_id}") from None


@router.get("/comparison")
async def comparison(state: State) -> dict:
    cfg = state.require_scenario().config
    splits = state.scenario.splits
    majority = majority_class_baseline(
        splits["train"][cfg.label_column], splits["test"][cfg.label_column],
        cfg.primary_metric,
    )
    rows, beats = [], None
    if state.baseline_run_id is not None:
        r = state.run_results[state.baseline_run_id]
        vs = r.vital_signs
        rows.append({
            "stage": "baseline", "revision_id": r.revision_id,
            "primary_metric": vs.primary_metric, "total_latency_ms": vs.total_latency_ms,
            "completed_predictions": vs.completed_predictions,
        })
        beats = vs.primary_metric is not None and vs.primary_metric > majority
    return {"rows": rows, "majority_class_baseline": majority, "beats_majority": beats}
