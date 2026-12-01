from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import StringConstraints

from app.modules.ingest.imports import YoutubeImportService
from app.modules.ingest.models import ImportAuthorizationNotice, ImportJobResponse

JobId = Annotated[str, StringConstraints(pattern=r"^job_[0-9a-f]{32}$")]


def import_router(get_service: Callable[[], YoutubeImportService]) -> APIRouter:
    router = APIRouter(tags=["source imports"])
    dependency = Depends(get_service)

    @router.get(
        "/api/v1/source-import/authorization", response_model=ImportAuthorizationNotice
    )
    def authorization() -> ImportAuthorizationNotice:
        return ImportAuthorizationNotice()

    @router.get("/api/v1/jobs/{job_id}", response_model=ImportJobResponse)
    def status(
        job_id: JobId, service: YoutubeImportService = dependency
    ) -> ImportJobResponse:
        return service.status(job_id)

    @router.post(
        "/api/v1/jobs/{job_id}/cancel",
        response_model=ImportJobResponse,
        status_code=202,
    )
    def cancel(
        job_id: JobId, service: YoutubeImportService = dependency
    ) -> ImportJobResponse:
        return service.cancel(job_id)

    return router
