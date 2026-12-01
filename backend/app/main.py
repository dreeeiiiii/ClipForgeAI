"""Composition root: dependencies are constructed once per application instance."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from sqlalchemy import Engine, text
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import JSONResponse, Response, StreamingResponse

from app.adapters.artifacts import SqliteArtifactRegistry
from app.adapters.audio import SqliteAudioStore
from app.adapters.diagnostics import WindowsResourceMonitor
from app.adapters.events import SqliteEventStore
from app.adapters.imports import SqliteImportQueue
from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.adapters.projects import SqliteProjectRepository
from app.adapters.proxy import SqliteProxyStore
from app.adapters.snapshots import SqliteSnapshotStore
from app.adapters.source_urls import PinnedSourceTransport, SystemSourceResolver
from app.adapters.uploads import DiskUploadStore
from app.adapters.workspace import Workspace
from app.api.artifacts import artifact_router
from app.api.audio import audio_router
from app.api.errors import error_response
from app.api.events import stream_events
from app.api.imports import import_router
from app.api.media import media_router
from app.api.projects import project_router
from app.api.proxy import proxy_router
from app.api.static import SpaStaticFiles
from app.api.uploads import upload_router
from app.config import REPOSITORY_ROOT, Settings
from app.database import create_database, verify_database
from app.domain.errors.codes import ErrorCode
from app.domain.media import MediaError
from app.domain.projects import ProjectConflict, ProjectNotFound
from app.domain.source_urls import SourceUrlError
from app.domain.uploads import UploadError
from app.modules.artifacts.service import ArtifactService
from app.modules.ingest.audio import AudioService
from app.modules.ingest.imports import YoutubeImportService
from app.modules.ingest.media import SourceInspectionService
from app.modules.ingest.proxy import ProxyService
from app.modules.ingest.service import UploadService
from app.modules.ingest.source_urls import SourceUrlClient
from app.modules.projects.service import ProjectService
from app.modules.system.models import Diagnostics, ResourceSnapshot
from app.modules.system.service import SystemService
from app.ports.events import EventStore


@dataclass(frozen=True)
class Services:
    settings: Settings
    database: Engine
    system: SystemService
    events: EventStore
    projects: ProjectService
    uploads: UploadService
    source_urls: SourceUrlClient
    imports: YoutubeImportService
    media: SourceInspectionService
    audio: AudioService
    proxy: ProxyService
    artifacts: ArtifactService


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
        audio=AudioService(
            SqliteAudioStore(SqliteJobStore(engine, config.max_queued_jobs))
        ),
        proxy=ProxyService(
            SqliteProxyStore(
                SqliteJobStore(engine, config.max_queued_jobs), config.preview_height
            ),
            config.preview_height,
        ),
        artifacts=ArtifactService(
            SqliteArtifactRegistry(
                SqliteJobStore(engine, config.max_queued_jobs), workspace
            ),
            config.artifact_ttl_days,
        ),
        events=SqliteEventStore(engine),
        projects=ProjectService(SqliteProjectRepository(engine)),
        media=SourceInspectionService(
            SqliteSourceInspectionStore(SqliteJobStore(engine, config.max_queued_jobs))
        ),
        imports=YoutubeImportService(
            SqliteImportQueue(SqliteJobStore(engine, config.max_queued_jobs))
        ),
        source_urls=SourceUrlClient(
            SystemSourceResolver(), PinnedSourceTransport(), config.max_upload_bytes
        ),
        uploads=UploadService(
            DiskUploadStore(
                engine, workspace, config.max_upload_bytes, config.disk_floor_bytes
            ),
            config.max_upload_bytes,
        ),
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
            services.source_urls.close()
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

    app.include_router(project_router(lambda: services.projects))
    app.include_router(
        upload_router(lambda: services.uploads, lambda: services.imports)
    )
    app.include_router(import_router(lambda: services.imports))
    app.include_router(media_router(lambda: services.media))
    app.include_router(audio_router(lambda: services.audio))
    app.include_router(proxy_router(lambda: services.proxy))
    app.include_router(artifact_router(lambda: services.artifacts))

    @app.exception_handler(MediaError)
    async def media_error(request: Request, error: MediaError) -> JSONResponse:
        return error_response(error.code)

    @app.exception_handler(SourceUrlError)
    async def source_url_error(request: Request, error: SourceUrlError) -> JSONResponse:
        return error_response(error.code)

    @app.exception_handler(UploadError)
    async def upload_error(request: Request, error: UploadError) -> JSONResponse:
        return error_response(error.code)

    @app.exception_handler(ProjectNotFound)
    async def project_not_found(
        request: Request, error: ProjectNotFound
    ) -> JSONResponse:
        return error_response(ErrorCode.PROJECT_NOT_FOUND)

    @app.exception_handler(ProjectConflict)
    async def project_conflict(
        request: Request, error: ProjectConflict
    ) -> JSONResponse:
        return error_response(
            ErrorCode.PROJECT_CONFLICT,
            detail=[{"message": str(error)}],
        )

    @app.middleware("http")
    async def local_requests(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.headers.get("host", "").lower() not in hosts:
            return error_response(ErrorCode.INVALID_HOST)
        origin = request.headers.get("origin")
        if origin is not None and origin not in origins:
            return error_response(ErrorCode.INVALID_ORIGIN)
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.headers.get("x-requested-with") != "clipforge"
        ):
            return error_response(ErrorCode.INVALID_ORIGIN)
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
        return error_response(ErrorCode.MEMORY_UNAVAILABLE)

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "location": list(item["loc"]),
                "message": item["msg"],
                "type": item["type"],
            }
            for item in error.errors()
        ]
        return error_response(ErrorCode.VALIDATION_ERROR, detail=details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        code = {404: ErrorCode.NOT_FOUND, 405: ErrorCode.METHOD_NOT_ALLOWED}.get(
            error.status_code,
            ErrorCode.VALIDATION_ERROR
            if error.status_code < 500
            else ErrorCode.INTERNAL_ERROR,
        )
        response = error_response(code)
        response.status_code = error.status_code
        if error.headers:
            response.headers.update(error.headers)
        return response

    @app.exception_handler(Exception)
    async def internal_error(request: Request, error: Exception) -> JSONResponse:
        response = error_response(ErrorCode.INTERNAL_ERROR)
        logging.getLogger(__name__).error(
            "Unhandled API error (trace response %s)",
            bytes(response.body).decode(),
            exc_info=error,
        )
        return response

    @app.get("/api/v1/events")
    async def events(
        request: Request,
        deps: Annotated[Services, Depends(get_services)],
        last_event_id: Annotated[
            int | None, Header(ge=0, le=9223372036854775807)
        ] = None,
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
            return error_response(ErrorCode.FRONTEND_NOT_BUILT)

    return app
