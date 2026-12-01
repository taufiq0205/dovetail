"""FastAPI application factory."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from dovetail.api.events import make_events_router
from dovetail.api.routers import demo, failures, graph, reconstruct, runs, scenario, transplant
from dovetail.api.state import AppState
from dovetail.domain.graph import GraphSpecError
from dovetail.domain.scenario import ScenarioConfigError
from dovetail.settings import get_settings


def create_app(data_dir: Path | None = None, frontend_origin: str | None = None) -> FastAPI:
    settings = get_settings()
    state = AppState.create(Path(data_dir) if data_dir else settings.data_dir)
    app = FastAPI(title="Dovetail")
    app.state.dovetail = state
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend_origin or settings.frontend_origin],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ScenarioConfigError)
    async def _scenario_error(_: Request, exc: ScenarioConfigError) -> JSONResponse:
        return JSONResponse({"field": exc.field_name, "detail": str(exc)}, status_code=422)

    @app.exception_handler(GraphSpecError)
    async def _graph_error(_: Request, exc: GraphSpecError) -> JSONResponse:
        errors = [{"path": v.path, "message": v.message} for v in exc.violations]
        return JSONResponse({"errors": errors}, status_code=422)

    for r in (scenario.router, graph.router, runs.router, failures.router, transplant.router,
              reconstruct.router, demo.router):
        app.include_router(r)
    app.include_router(make_events_router(state.bus))
    return app
