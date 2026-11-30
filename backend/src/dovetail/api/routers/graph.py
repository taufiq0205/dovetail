"""Graph revision routes (R3, R4.1, R4.2, R4.9)."""
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import JSONResponse

from dovetail.api.state import AppState, get_state
from dovetail.domain.events import make_event
from dovetail.domain.graph import parse_graph_spec, print_graph_spec
from dovetail.domain.validation import validate_graph

log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]


def _load(state: AppState, revision_id: str) -> dict:
    try:
        spec = state.revisions.get(revision_id)
    except KeyError:
        raise HTTPException(404, f"Unknown revision: {revision_id}") from None
    return {"revision_id": revision_id, "spec": print_graph_spec(spec)}


@router.post("/graph", status_code=201)
async def submit_graph(state: State, doc: Annotated[Any, Body()]):
    spec = parse_graph_spec(doc)  # GraphSpecError -> 422 (app handler)
    scenario = state.require_scenario()
    result = validate_graph(spec, state.registry.snapshot(), scenario.config.feature_columns)
    if not result.accepted:
        errors = [
            {"code": e.code, "node_ids": list(e.node_ids), "edge_id": e.edge_id,
             "detail": e.detail}
            for e in result.errors
        ]
        return JSONResponse({"errors": errors}, status_code=422)
    revision_id = state.revisions.add(spec)
    log.info("revision stored", extra={"revision_id": revision_id})
    return {"revision_id": revision_id}


# Declared before /graph/{revision_id} so "active" is not read as an id.
@router.get("/graph/active")
async def get_active(state: State) -> dict:
    if state.active_revision_id is None:
        raise HTTPException(404, "No active revision")
    return _load(state, state.active_revision_id)


@router.get("/graph/{revision_id}")
async def get_graph(revision_id: str, state: State) -> dict:
    return _load(state, revision_id)


@router.post("/graph/{revision_id}/activate")
async def activate(revision_id: str, state: State) -> dict:
    _load(state, revision_id)  # 404 if unknown
    previous, state.active_revision_id = state.active_revision_id, revision_id
    state.bus(make_event(
        "active_revision_changed", revision_id, None, [], {"previous_revision_id": previous}
    ))
    log.info("revision activated", extra={"revision_id": revision_id, "previous": previous})
    return {"active_revision_id": revision_id}
