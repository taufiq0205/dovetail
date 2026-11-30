"""Scenario and organ routes (R1.5, R2.7)."""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool

from dovetail.api.state import AppState, get_state
from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.trainer import Trainer

log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]


@router.post("/scenario/load")
async def load(state: State) -> dict:
    path = state.data_dir / "scenario" / "scenario_config.json"
    state.scenario = await run_in_threadpool(load_scenario, path, state.data_dir)
    sizes = {k: len(v) for k, v in state.scenario.splits.items()}
    log.info("scenario loaded", extra={"splits": sizes})
    return {"config": state.scenario.config.model_dump(), "split_sizes": sizes}


@router.post("/organs/train-base", status_code=201)
async def train_base(state: State) -> list[dict]:
    scenario = state.require_scenario()
    organs = await run_in_threadpool(Trainer(state.registry).train_base_organs, scenario)
    log.info("base organs trained", extra={"organs": [o.organ_id for o in organs]})
    return [o.model_dump() for o in organs]


@router.get("/organs")
async def list_organs(state: State) -> list[dict]:
    return [o.model_dump() for o in state.registry.list_organs()]
