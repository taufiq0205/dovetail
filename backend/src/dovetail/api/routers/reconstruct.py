"""Reconstruction routes: train/evaluate a student, then activate an eligible one (R13, R14, R15.2)."""
import logging
from dataclasses import asdict
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from dovetail.api.routers.transplant import _degraded
from dovetail.api.state import AppState, StoredReconstruction, get_state
from dovetail.domain.events import make_event
from dovetail.domain.validation import validate_graph
from dovetail.services.reconstruction import ReconstructionPreconditionError, ReconstructionTrainer
log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]
class ReconstructRequest(BaseModel):
    organ_id: str  # the failed (unavailable) organ to rebuild
    version: int
@router.post("/reconstruct", status_code=201)
async def reconstruct(req: ReconstructRequest, state: State) -> dict:
    scenario = state.require_scenario()
    try:
        state.registry.get_meta(req.organ_id, req.version)
    except KeyError:
        raise HTTPException(404, f"Unknown organ {req.organ_id} v{req.version}") from None
    trainer = ReconstructionTrainer(state.registry, state.history, state.bus,
                                    revision_id=state.active_revision_id or "")
    try:
        outcome = await run_in_threadpool(
            trainer.reconstruct, req.organ_id, req.version, scenario)
    except ReconstructionPreconditionError as exc:
        raise HTTPException(422, {"detail": exc.reason, "available": exc.available,
                                  "required": exc.required}) from exc
    recon_id = f"recon-{len(state.reconstructions) + 1:04d}"
    state.reconstructions[recon_id] = StoredReconstruction(outcome, req.organ_id, req.version)
    state.last_reconstruction_id = recon_id
    return {"reconstruction_id": recon_id, **asdict(outcome)}
@router.post("/reconstruct/{reconstruction_id}/activate")
async def activate_reconstruction(reconstruction_id: str, state: State) -> dict:
    scenario = state.require_scenario()
    stored = state.reconstructions.get(reconstruction_id)
    if stored is None:
        raise HTTPException(404, f"Unknown reconstruction: {reconstruction_id}")
    out = stored.outcome
    if not out.eligible:
        raise HTTPException(409, {"detail": "Student is not eligible for activation",
                                  "agreement": out.agreement,
                                  "majority_agreement": out.majority_agreement})
    rev = _degraded(state)  # the same starting point the transplant used (R14.4)
    targets = [n.node_id for n in rev.spec.nodes if n.kind == "Organ_Node"
               and (n.organ_id, n.organ_version) == (stored.failed_organ_id, stored.failed_version)]
    if not targets:
        raise HTTPException(404, "The failed organ is not in the degraded revision")
    spec = rev.spec.model_copy(update={"nodes": [
        n.model_copy(update={"organ_id": out.organ_id, "organ_version": out.organ_version})
        if n.node_id in targets else n for n in rev.spec.nodes]})
    result = validate_graph(spec, state.registry.snapshot(), list(scenario.config.feature_columns))
    if not result.accepted:
        raise HTTPException(422, {"detail": "Graph validation failed",
                                  "errors": [f"{e.code}: {e.detail}" for e in result.errors]})
    new_id = state.revisions.add(spec)
    previous, state.active_revision_id = state.active_revision_id, new_id
    state.bus(make_event("active_revision_changed", new_id, None, [],
                         {"previous_revision_id": previous, "reason": "reconstruction"}))
    for node_id in targets:
        state.injector.restore_node(node_id)  # the failed organ is replaced
        state.bus(make_event("node_state", new_id, None, [node_id], {"state": "Recovering"}))
    state.reconstructed_revision_id, state.recovering_node_id = new_id, targets[0]
    state.last_reconstruction_id = reconstruction_id
    return {"activated": True, "revision_id": new_id, "organ_id": out.organ_id,
            "organ_version": out.organ_version}
