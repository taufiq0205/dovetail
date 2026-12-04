"""Demo_Sequence routes: run the scripted demo and reset it (R19.1-R19.4)."""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from dovetail.api.state import AppState, get_state
from dovetail.domain.events import make_event
from dovetail.services.demo import (
    DemoCheckFailure,
    DemoRunner,
    DemoSequenceComplete,
    StepResult,
    next_stage,
)

log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]


def _step_dict(r: StepResult) -> dict:
    return {"step": r.step, "revision_id": r.revision_id, "primary_metric": r.primary_metric}


def _emit_step(state: AppState, r: StepResult) -> None:
    """Runs in the worker thread; the bus is thread-safe. One event per completed stage."""
    state.bus(make_event("demo_step", r.revision_id, None, [],
                         {**_step_dict(r), "detail": r.detail}))


_HINTS = {
    "baseline": "The three models must beat always guessing the most common class, and here they did not.",
    "fallback": "With the logreg model disabled the score must drop. Here it did not, "
                "so the demo cannot show the damage.",
    "transplant": "The replacement model must pass the score threshold and beat the damaged system. "
                  "Here it did not.",
    "reconstruction": "Rebuilding the lost model needs enough recorded predictions and a visible "
                      "score gap to win back. Here that was not met.",
}


def _hint(step: str) -> str:
    """Plain-language reason shown to the user; the check itself is unchanged."""
    return ("The demo's own check stopped here; your file is not broken. "
            + _HINTS.get(step, "The demo could not show this step on this data.")
            + " Some valid datasets cannot pass every check. Try one of the ready-made datasets.")


def _check_failed(state: AppState, exc: DemoCheckFailure) -> JSONResponse:
    body = {"step": exc.step, "measured": exc.measured, "threshold": exc.threshold}
    state.bus(make_event("demo_check_failed", state.active_revision_id or "", None, [], body))
    log.warning("demo check failed", extra=body)
    return JSONResponse({"detail": str(exc), **body, "hint": _hint(exc.step)}, status_code=409)


@router.post("/demo/run")
async def run_demo(state: State):
    async with state.run_lock:  # shares the one-run-at-a-time lock with POST /runs
        try:
            results = await run_in_threadpool(
                DemoRunner(state, lambda r: _emit_step(state, r)).run)
        except DemoCheckFailure as exc:
            return _check_failed(state, exc)
    return {"steps": [_step_dict(r) for r in results]}


@router.post("/demo/step")
async def step_demo(state: State):
    async with state.run_lock:  # whole body, so the complete-check and the run cannot race
        try:
            r = await run_in_threadpool(DemoRunner(state, lambda r: _emit_step(state, r)).step)
        except DemoSequenceComplete:
            return JSONResponse(
                {"detail": "Demo sequence complete; POST /demo/reset to replay"},
                status_code=409)
        except DemoCheckFailure as exc:
            return _check_failed(state, exc)
        return {**_step_dict(r), "completed_predictions": r.completed_predictions,
                "next_step": next_stage(state.demo_completed)}


@router.post("/demo/reset")
async def reset_demo(state: State) -> dict:
    async with state.run_lock:
        await run_in_threadpool(DemoRunner(state).reset)
    return {"active_revision_id": state.active_revision_id}
