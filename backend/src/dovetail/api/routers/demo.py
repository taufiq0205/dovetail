"""Demo_Sequence routes: run the scripted demo and reset it (R19.1-R19.4)."""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from dovetail.api.state import AppState, get_state
from dovetail.domain.events import make_event
from dovetail.services.demo import DemoCheckFailure, DemoRunner, StepResult

log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]


def _step_dict(r: StepResult) -> dict:
    return {"step": r.step, "revision_id": r.revision_id, "primary_metric": r.primary_metric}


@router.post("/demo/run")
async def run_demo(state: State):
    def on_step(r: StepResult) -> None:  # runs in the worker thread; the bus is thread-safe
        state.bus(make_event("demo_step", r.revision_id, None, [],
                             {**_step_dict(r), "detail": r.detail}))

    async with state.run_lock:  # shares the one-run-at-a-time lock with POST /runs
        try:
            results = await run_in_threadpool(DemoRunner(state, on_step).run)
        except DemoCheckFailure as exc:
            body = {"step": exc.step, "measured": exc.measured, "threshold": exc.threshold}
            state.bus(make_event("demo_check_failed", state.active_revision_id or "", None, [],
                                 body))
            log.warning("demo check failed", extra=body)
            return JSONResponse({"detail": str(exc), **body}, status_code=409)
    return {"steps": [_step_dict(r) for r in results]}


@router.post("/demo/reset")
async def reset_demo(state: State) -> dict:
    async with state.run_lock:
        await run_in_threadpool(DemoRunner(state).reset)
    return {"active_revision_id": state.active_revision_id}
