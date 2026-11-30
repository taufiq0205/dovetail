"""Failure injection, restore and rollback routes (R8.1, R8.2, R8.4, R9.6)."""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from dovetail.api.state import AppState, get_state
from dovetail.domain.events import make_event

log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]


class NodeRequest(BaseModel):
    node_id: str


class ArtifactRequest(BaseModel):
    organ_id: str
    version: int
    node_id: str | None = None


class RestoreRequest(BaseModel):
    node_id: str | None = None
    organ_id: str | None = None
    version: int | None = None


def _organ_node(state: AppState, node_id: str) -> tuple[str, int]:
    if state.active_revision_id is None:
        raise HTTPException(409, "No active revision; activate one first")
    found = state.organ_for_node(node_id)
    if found is None:
        raise HTTPException(404, f"No Organ_Node {node_id!r} in the active revision")
    return found


@router.post("/failures/disable-node")
async def disable_node(req: NodeRequest, state: State) -> dict:
    organ_id, _ = _organ_node(state, req.node_id)
    state.injector.disable_node(req.node_id, organ_id=organ_id)
    return {"disabled_nodes": sorted(state.injector.disabled_nodes())}


@router.post("/failures/unavailable-artifact")
async def unavailable_artifact(req: ArtifactRequest, state: State) -> dict:
    try:
        state.registry.get_meta(req.organ_id, req.version)
    except KeyError:
        raise HTTPException(404, f"Unknown organ {req.organ_id} v{req.version}") from None
    state.injector.make_artifact_unavailable(req.organ_id, req.version, node_id=req.node_id)
    return {"organ_id": req.organ_id, "version": req.version, "availability": "unavailable"}


@router.post("/failures/restore")
async def restore(req: RestoreRequest, state: State) -> dict:
    has_artifact = req.organ_id is not None and req.version is not None
    if req.node_id is None and not has_artifact:
        raise HTTPException(422, "Provide node_id and/or organ_id with version")
    if (req.organ_id is None) != (req.version is None):
        raise HTTPException(422, "organ_id and version must be given together")
    if has_artifact:
        try:
            state.registry.get_meta(req.organ_id, req.version)
        except KeyError:
            raise HTTPException(404, f"Unknown organ {req.organ_id} v{req.version}") from None
        state.injector.restore_artifact(req.organ_id, req.version, node_id=req.node_id)
    if req.node_id is not None:
        organ = state.organ_for_node(req.node_id)
        state.injector.restore_node(req.node_id, organ_id=organ[0] if organ else req.organ_id)
    return {"disabled_nodes": sorted(state.injector.disabled_nodes())}


@router.post("/rollback")
async def rollback(state: State) -> dict:
    target = state.last_working_revision_id
    if target is None:
        raise HTTPException(409, "No Last_Working_Revision to roll back to")
    previous, state.active_revision_id = state.active_revision_id, target
    state.bus(make_event(
        "active_revision_changed", target, None, [],
        {"previous_revision_id": previous, "reason": "rollback"},
    ))
    log.info("rolled back", extra={"revision_id": target, "previous": previous})
    return {"active_revision_id": target}
