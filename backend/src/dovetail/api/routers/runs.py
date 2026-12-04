"""Run and comparison routes (R5.2, R6, R15.1, R15.2)."""
import logging
from datetime import datetime
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from dovetail.api.state import AppState, get_state
from dovetail.domain.events import make_event
from dovetail.domain.metrics import majority_class_baseline
from dovetail.domain.reconstruction import (
    ExampleRow, align_proba, gap_recovery, meets_recovery_threshold, partition_history,
    select_examples)
from dovetail.services.reconstruction import HOLDOUT_FRACTION
from dovetail.domain.organs import ArtifactUnavailableError
from dovetail.services.health import NoSurvivingOrganError
from dovetail.domain.revisions import is_clean_run, next_last_working
from dovetail.domain.run import GraphRevision, RunResult

log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]


class RunRequest(BaseModel):
    split: Literal["train", "validation", "test", "history"] = "test"


def _diff(state: AppState, result: RunResult) -> float | None:
    base = state.run_results.get(state.baseline_run_id or "")
    a, b = result.vital_signs.primary_metric, base and base.vital_signs.primary_metric
    return None if a is None or b is None else a - b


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
        except (ArtifactUnavailableError, NoSurvivingOrganError) as exc:
            raise HTTPException(409, str(exc)) from exc
        state.run_results[run_id] = result
        rows = len(scenario.splits[split])
        state.last_working_revision_id = next_last_working(
            state.last_working_revision_id, result, rows
        )
        if (split == "test" and state.baseline_revision_id is None
                and is_clean_run(result, rows)):
            state.baseline_revision_id, state.baseline_run_id = revision_id, run_id
        if split == "test" and result.degraded:
            state.degraded_revision_id, state.degraded_run_id = revision_id, run_id
            result.metric_diff_vs_baseline = _diff(state, result)
        if split == "test" and revision_id == state.reconstructed_revision_id:
            state.reconstructed_run_id = run_id  # the `reconstructed` stage (R14.5, R15.1)
        if state.recovering_node_id and revision_id in (
                state.transplanted_revision_id, state.reconstructed_revision_id):
            if split == "test":  # the `transplanted` stage (R12.4)
                if revision_id == state.transplanted_revision_id:
                    state.transplanted_run_id = run_id
                dres = state.run_results.get(state.degraded_run_id or "")
                a, b = result.vital_signs.primary_metric, dres and dres.vital_signs.primary_metric
                result.metric_diff_vs_degraded = None if a is None or b is None else a - b
            if not result.degraded:  # first successful run (R12.5)
                state.bus(make_event("node_state", revision_id, run_id,
                                     [state.recovering_node_id], {"state": "Healthy"}))
                state.recovering_node_id = None
    log.info("run completed", extra={"run_id": run_id, "revision_id": revision_id,
                                     "split": split})
    return result


@router.get("/runs/{run_id}")
async def get_run(run_id: str, state: State) -> RunResult:
    try:
        return state.run_results[run_id]
    except KeyError:
        raise HTTPException(404, f"Unknown run: {run_id}") from None


def _reconstruction_metrics(state: AppState, threshold: float) -> dict:
    """Agreement, majority agreement, Gap_Recovery and its threshold check (R14.5-14.7, R15.3)."""
    stored = state.reconstructions.get(state.last_reconstruction_id or "")
    out: dict = {"agreement": None, "majority_prediction_agreement": None,
                 "gap_recovery": None, "gap_recovery_undefined": False,
                 "gap_recovery_note": None, "meets_recovery_threshold": None}
    if stored:
        out["agreement"] = stored.outcome.agreement
        out["majority_prediction_agreement"] = stored.outcome.majority_agreement
    scores = [state.run_results[i].vital_signs.primary_metric if i else None
              for i in (state.baseline_run_id, state.degraded_run_id, state.reconstructed_run_id)]
    if None in scores:
        return out
    gap = gap_recovery(*scores)
    out["gap_recovery"] = gap
    out["gap_recovery_undefined"] = gap is None
    out["gap_recovery_note"] = "no baseline-to-degraded gap" if gap is None else None
    out["meets_recovery_threshold"] = meets_recovery_threshold(gap, threshold)
    return out


@router.get("/comparison")
async def comparison(state: State) -> dict:
    cfg = state.require_scenario().config
    splits = state.scenario.splits
    majority = majority_class_baseline(
        splits["train"][cfg.label_column], splits["test"][cfg.label_column],
        cfg.primary_metric,
    )
    rows, beats = [], None
    for stage, run_id in (("baseline", state.baseline_run_id),
                          ("degraded", state.degraded_run_id),
                          ("transplanted", state.transplanted_run_id),
                          ("reconstructed", state.reconstructed_run_id)):
        if run_id is None:
            continue
        r = state.run_results[run_id]
        vs = r.vital_signs
        rows.append({
            "stage": stage, "revision_id": r.revision_id,
            "primary_metric": vs.primary_metric, "total_latency_ms": vs.total_latency_ms,
            "completed_predictions": vs.completed_predictions,
        })
        if stage == "baseline":
            beats = vs.primary_metric is not None and vs.primary_metric > majority
    diff = None
    if state.degraded_run_id is not None:
        diff = _diff(state, state.run_results[state.degraded_run_id])
    tdiff = None
    if state.transplanted_run_id is not None:
        tdiff = state.run_results[state.transplanted_run_id].metric_diff_vs_degraded
    return {**_reconstruction_metrics(state, cfg.recovery_threshold), "rows": rows, "transplanted_vs_degraded": tdiff, "majority_class_baseline": majority, "beats_majority": beats,
            "degraded_vs_baseline": diff, "test_rows": len(splits["test"]),
            "recovery_threshold": cfg.recovery_threshold, "repairs": _repairs(state),
            "distillation": state.distillation}


@router.get("/comparison/examples")
async def comparison_examples(state: State) -> dict:
    """Held-out rows where the original and student probabilities are compared (R7)."""
    cfg = state.require_scenario().config
    stored = state.reconstructions.get(state.last_reconstruction_id or "")
    if stored is None:
        raise HTTPException(409, "No reconstruction yet")
    failed = state.registry.get_meta(stored.failed_organ_id, stored.failed_version)  # metadata only
    out = stored.outcome
    records = state.history.read_for_organ(stored.failed_organ_id, stored.failed_version)
    _, holdout = partition_history(records, cfg.random_seed, HOLDOUT_FRACTION)
    holdout = [r for r in holdout if r.proba is not None]  # hard-label history has no vectors
    try:
        student = state.registry.load_estimator(out.organ_id, out.organ_version)
    except ArtifactUnavailableError as exc:
        raise HTTPException(409, str(exc)) from exc
    order = list(failed.class_ordering)
    rows = []
    if holdout:
        X = pd.DataFrame([[r.inputs[f] for f in failed.feature_schema] for r in holdout],
                         columns=failed.feature_schema)
        sproba = await run_in_threadpool(student.predict_proba, X)  # columns follow class_order
        rows = [ExampleRow(r.row_index, r.predicted_class,
                           align_proba(r.proba, r.class_ordering or order, order), sproba[i].tolist())
                for i, r in enumerate(holdout)]
    examples, missing = select_examples(rows, order)
    return {"seed": cfg.random_seed, "holdout_fraction": HOLDOUT_FRACTION,
            "holdout_rows": len(holdout),
            "student": {"organ_id": out.organ_id, "version": out.organ_version},
            "failed": {"organ_id": stored.failed_organ_id, "version": stored.failed_version},
            "class_order": order, "examples": examples, "missing_rules": missing}


def _seconds_between(start: str | None, end: str | None) -> float | None:
    if start is None or end is None:
        return None
    parse = lambda t: datetime.fromisoformat(t.replace("Z", "+00:00"))  # noqa: E731
    return (parse(end) - parse(start)).total_seconds()


def _repairs(state: AppState) -> list[dict]:
    """Per-repair comparison data for the transplanted and reconstructed stages (R4, R6, R8.2)."""
    runs = {s: state.run_results[i] for s, i in (("transplanted", state.transplanted_run_id),
                                                  ("reconstructed", state.reconstructed_run_id))
            if i is not None}
    out = []
    for stage, r in runs.items():
        t = runs.get("transplanted")
        out.append({
            "stage": stage,
            "started_from_revision_id": state.repair_started_from.get(stage),
            "evaluated_rows": r.vital_signs.completed_predictions,
            "failure_injected_at": state.failure_injected_at,
            "recovered_at": r.completed_at,
            "time_to_recover_s": _seconds_between(state.failure_injected_at, r.completed_at),
            # reconstruction ran after the transplant stage finished (R8.2)
            "includes_transplant": (stage == "reconstructed" and t is not None
                                    and t.completed_at is not None and r.completed_at is not None
                                    and t.completed_at < r.completed_at),
        })
    return out
