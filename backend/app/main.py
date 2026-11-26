"""Composition root: dependencies are constructed once per application instance."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, Request
from pydantic import BaseModel
from sqlalchemy import Engine, text
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import JSONResponse, Response, StreamingResponse

from app.adapters.diagnostics import WindowsResourceMonitor
from app.adapters.events import SqliteEventStore
from app.adapters.snapshots import SqliteSnapshotStore
from app.adapters.workspace import Workspace
from app.api.events import stream_events
from app.api.static import SpaStaticFiles
from app.config import REPOSITORY_ROOT, Settings
from app.database import create_database, verify_database
from app.modules.system.models import Diagnostics, ResourceSnapshot
from app.modules.system.service import SystemService
from app.ports.events import EventStore


@dataclass(frozen=True)
class Services:
    settings: Settings
    database: Engine
    system: SystemService
    events: EventStore


class HealthResponse(BaseModel):
    status: str
    database: str


def create_app(
    settings: Settings | None = None, *, frontend_dir: Path | None = None
) -> FastAPI:
    config = settings if settings is not None else Settings()
    workspace = Workspace(config.data_dir)
    workspace.initialize()
    engine = create_database(workspace.resolve("clipforge.db", write=True))
    services = Services(
        settings=config,
        database=engine,
        events=SqliteEventStore(engine),
        system=SystemService(
            WindowsResourceMonitor(config), SqliteSnapshotStore(engine)
        ),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            verify_database(services.database)
            services.system.diagnostics()
            yield
        finally:
            services.database.dispose()

    app = FastAPI(title="ClipForge AI", version="0.1.0", lifespan=lifespan)
    app.state.services = services
    port = services.settings.port
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if port == 80:
        hosts.update({"127.0.0.1", "localhost"})
    origins = {f"http://{host}" for host in hosts}

    def get_services() -> Services:
        return services

    def rejected(code: str, message: str) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": code,
                    "class": "Validation",
                    "message": message,
                    "hint": "Use the local ClipForge application origin.",
                    "retryable": False,
                    "trace_id": uuid4().hex,
                    "at": datetime.now(UTC).isoformat(),
                }
            },
        )

    @app.middleware("http")
    async def local_requests(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.headers.get("host", "").lower() not in hosts:
            return rejected("INVALID_HOST", "Request host is not allowed.")
        origin = request.headers.get("origin")
        if origin is not None and origin not in origins:
            return rejected("INVALID_ORIGIN", "Request origin is not allowed.")
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.headers.get("x-requested-with") != "clipforge"
        ):
            return rejected(
                "INVALID_ORIGIN",
                "State-changing requests require the ClipForge header.",
            )
        return await call_next(request)

    @app.get("/api/v1/health", response_model=HealthResponse)
    def health(deps: Annotated[Services, Depends(get_services)]) -> HealthResponse:
        with deps.database.connect() as connection:
            connection.execute(text("SELECT 1"))
        return HealthResponse(status="ok", database="ok")

    @app.get("/api/v1/system/diagnostics", response_model=Diagnostics)
    def diagnostics(deps: Annotated[Services, Depends(get_services)]) -> Diagnostics:
        return deps.system.diagnostics()

    @app.get("/api/v1/system/resources", response_model=ResourceSnapshot)
    def resources(deps: Annotated[Services, Depends(get_services)]) -> ResourceSnapshot:
        return deps.system.resources()

    @app.exception_handler(OSError)
    async def measurement_error(request: Request, error: OSError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "MEMORY_UNAVAILABLE",
                    "class": "Resource",
                    "message": "System resources could not be measured.",
                    "hint": "Retry diagnostics before processing media.",
                    "retryable": True,
                    "trace_id": uuid4().hex,
                    "at": datetime.now(UTC).isoformat(),
                }
            },
        )

    @app.get("/api/v1/events")
    async def events(
        request: Request,
        deps: Annotated[Services, Depends(get_services)],
        last_event_id: Annotated[int | None, Header(ge=0)] = None,
    ) -> StreamingResponse:
        return StreamingResponse(
            stream_events(deps.events, last_event_id, request.is_disconnected),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    dist = (
        frontend_dir if frontend_dir is not None else REPOSITORY_ROOT / "frontend/dist"
    )
    if (dist / "index.html").is_file():
        app.mount(
            "/",
            SpaStaticFiles(directory=dist, html=True, follow_symlink=False),
            name="frontend",
        )
    else:

        @app.get("/", include_in_schema=False)
        def frontend_missing() -> JSONResponse:
            return JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "code": "FRONTEND_NOT_BUILT",
                        "class": "Capability",
                        "message": "Build the frontend with npm run build in frontend/.",
                        "retryable": False,
                    }
                },
            )

    return app
