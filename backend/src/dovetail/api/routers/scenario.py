"""Scenario and organ routes (R1.5, R2.7)."""
import io
import logging
from pathlib import Path
from typing import Annotated

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from dovetail.api.state import AppState, get_state
from dovetail.domain.dataset_check import (
    MAX_FEATURES, MAX_ROWS, MIN_CLASSES, MIN_ROWS, check_dataset)
from dovetail.domain.dataset_presets import PRESETS
from dovetail.infra.scenario_loader import load_scenario
from dovetail.services.scenario_swap import active_info, build_config, install_custom, reset_default, slug
from dovetail.services.trainer import Trainer

log = logging.getLogger(__name__)
router = APIRouter()
State = Annotated[AppState, Depends(get_state)]


@router.post("/scenario/load")
async def load(state: State) -> dict:
    path = state.scenario_root / "scenario" / "scenario_config.json"
    state.scenario = await run_in_threadpool(load_scenario, path, state.scenario_root)
    sizes = {k: len(v) for k, v in state.scenario.splits.items()}
    log.info("scenario loaded", extra={"splits": sizes})
    return {"config": state.scenario.config.model_dump(), "split_sizes": sizes}


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
LIMITS = {
    "min_rows": MIN_ROWS, "max_rows": MAX_ROWS, "max_features": MAX_FEATURES,
    "min_classes": MIN_CLASSES, "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
    "rules": [
        "Feature columns must be numbers (no text).",
        "No empty cells in the features or the label column.",
        f"At least {MIN_CLASSES} classes in the label column.",
        f"{MIN_ROWS} to {MAX_ROWS:,} rows (CPU-friendly limits).",
        f"At most {MAX_FEATURES} feature columns (CPU-friendly limit).",
    ],
    "demo_note": ("The demo always trains logreg, randforest and histgb, always disables logreg, "
                  "and may stop with a 'may fail' message on a valid file."),
}


def _fail(status: int, code: str, message: str) -> JSONResponse:
    """Same body shape as a failed dataset check, so the client reads one format."""
    return JSONResponse({"detail": message, "ok": False, "errors": [{"code": code, "message": message}],
                         "warnings": []}, status_code=status)


@router.get("/scenario/datasets")
async def datasets(state: State) -> dict:
    active = await run_in_threadpool(active_info, state)
    return {"presets": [p.model_dump() for p in PRESETS.values()], "limits": LIMITS, "active": active}


@router.post("/scenario/upload")
async def upload(
    state: State,
    file: Annotated[UploadFile, File()],
    label_column: Annotated[str | None, Form()] = None,
    dataset_id: Annotated[str | None, Form()] = None,
    preset: Annotated[str | None, Form()] = None,
    feature_columns: Annotated[str | None, Form(description="comma-separated; default: all")] = None,
):
    chosen = PRESETS.get(preset) if preset else None
    if preset and chosen is None:
        return _fail(422, "unknown_preset", f"unknown preset `{preset}`; see GET /scenario/datasets")
    label = chosen.label_column if chosen else label_column
    if not label:
        return _fail(422, "label_required", "say which column to predict (label_column)")
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        return _fail(413, "file_too_large", f"file is over {LIMITS['max_upload_mb']} MB")
    try:
        df = await run_in_threadpool(pd.read_csv, io.BytesIO(raw))
    except ValueError as exc:  # empty, undecodable and malformed files all raise ValueError subclasses
        return _fail(422, "not_csv", f"could not read the file as a CSV: {exc}")
    wanted = [c.strip() for c in feature_columns.split(",") if c.strip()] if feature_columns else None
    report = await run_in_threadpool(
        check_dataset, df, label, wanted,
        min_history_records=chosen.settings.min_history_records if chosen else None)
    if not report.ok:
        return JSONResponse({"detail": "Dataset check failed", **report.model_dump()}, status_code=422)

    name = chosen.id if chosen else slug(dataset_id or Path(file.filename or "").stem)
    config = build_config(name, label, report.feature_columns, report.rows, chosen)
    if state.run_lock.locked():  # no await between this check and acquiring the lock
        raise HTTPException(409, "A run is in progress; try again when it finishes")
    async with state.run_lock:
        await run_in_threadpool(install_custom, state, raw, config)
    log.info("dataset uploaded", extra={"dataset_id": name, "rows": report.rows})
    return {**report.model_dump(), "active": await run_in_threadpool(active_info, state)}


@router.post("/scenario/reset-default")
async def reset_to_default(state: State) -> dict:
    if state.run_lock.locked():
        raise HTTPException(409, "A run is in progress; try again when it finishes")
    async with state.run_lock:
        await run_in_threadpool(reset_default, state)
    return {"active": await run_in_threadpool(active_info, state)}


@router.post("/organs/train-base", status_code=201)
async def train_base(state: State) -> list[dict]:
    scenario = state.require_scenario()
    organs = await run_in_threadpool(Trainer(state.registry).train_base_organs, scenario)
    log.info("base organs trained", extra={"organs": [o.organ_id for o in organs]})
    return [o.model_dump() for o in organs]


@router.get("/organs")
async def list_organs(state: State) -> list[dict]:
    return [o.model_dump() for o in state.registry.list_organs()]
