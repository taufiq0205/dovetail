"""Transplant routes: train a candidate, then check / evaluate / activate it (R11, R12, R15.2)."""
import logging
from dataclasses import asdict
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from dovetail.api.state import AppState, get_state
from dovetail.domain.adapter import IncompatibleCandidateError
from dovetail.domain.events import make_event
from dovetail.domain.run import GraphRevision
from dovetail.services.trainer import Trainer
from dovetail.services.transplant import TransplantService
log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]
class CandidateRequest(BaseModel):
    node_id: str  # the failed Organ_Node the candidate should replace
class TransplantRequest(BaseModel):
    organ_id: str
    version: int
    node_id: str
    mode: Literal["check", "evaluate", "activate"]
def _degraded(state: AppState) -> GraphRevision:
    if state.degraded_revision_id is None:
        raise HTTPException(409, "No degraded run yet; inject a failure and run first")
    rid = state.degraded_revision_id
    return GraphRevision(revision_id=rid, spec=state.revisions.get(rid))
def _incompatible(missing: list[str], mismatched: list[str], detail: str) -> HTTPException:
    return HTTPException(422, {"detail": detail, "missing_features": missing,
                               "mismatched_classes": mismatched})
@router.post("/organs/train-candidate", status_code=201)
async def train_candidate(req: CandidateRequest, state: State) -> dict:
    scenario = state.require_scenario()
    rev = _degraded(state)
    node = next((n for n in rev.spec.nodes
                 if n.node_id == req.node_id and n.kind == "Organ_Node"), None)
    if node is None:
        raise HTTPException(404, f"No Organ_Node {req.node_id!r} in the degraded revision")
    meta = await run_in_threadpool(
        Trainer(state.registry).train_transplant_candidate, scenario, node.organ_id)
    return meta.model_dump()
@router.post("/transplant")
async def transplant(req: TransplantRequest, state: State) -> dict:
    scenario = state.require_scenario()
    rev = _degraded(state)
    try:
        candidate = state.registry.get_meta(req.organ_id, req.version)
    except KeyError:
        raise HTTPException(404, f"Unknown organ {req.organ_id} v{req.version}") from None

    def activate(revision_id: str) -> None:
        previous, state.active_revision_id = state.active_revision_id, revision_id
        state.bus(make_event("active_revision_changed", revision_id, None, [],
                             {"previous_revision_id": previous, "reason": "transplant"}))

    svc = TransplantService(state.registry, state.revisions, state.bus, activate)
    try:
        if req.mode == "activate":
            out = await run_in_threadpool(
                svc.transplant, candidate, req.node_id, rev, scenario)
            if out.activated:
                state.injector.restore_node(req.node_id)  # the failed organ is replaced
                state.transplanted_revision_id = out.revision_id
                state.recovering_node_id = req.node_id
                state.bus(make_event("node_state", out.revision_id, None, [req.node_id],
                                     {"state": "Recovering"}))
            return asdict(out)
        report = svc.check(candidate, req.node_id, rev)
        if not report.compatible:
            if report.missing_features or report.mismatched_classes:
                raise _incompatible(report.missing_features, report.mismatched_classes,
                                    "Incompatible candidate")
            raise _incompatible([], [], "Candidate output port type is not ClassProbabilities")
        out = {k: v for k, v in asdict(report).items() if k != "adapter"}
        if req.mode == "evaluate":
            score = await run_in_threadpool(svc.evaluate, candidate, report.adapter, scenario)
            thr = scenario.config.transplant_threshold
            out |= {"score": score, "threshold": thr, "passed": score >= thr}
        return out
    except IncompatibleCandidateError as exc:
        raise _incompatible(exc.missing_features, exc.mismatched_classes,
                            "Incompatible candidate") from exc
    except ValueError as exc:
        raise _incompatible([], [], str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
