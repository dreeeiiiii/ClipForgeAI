from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.modules.ingest.models import UploadResponse
from app.modules.ingest.service import UploadService
from app.modules.projects.models import ProjectId


def upload_router(get_service: Callable[[], UploadService]) -> APIRouter:
    router = APIRouter(prefix="/api/v1/projects", tags=["sources"])
    dependency = Depends(get_service)

    @router.post(
        "/{project_id}/sources", response_model=UploadResponse, status_code=201
    )
    async def upload(
        project_id: ProjectId,
        request: Request,
        filename: Annotated[str, Query(min_length=1, max_length=255)],
        service: UploadService = dependency,
    ) -> UploadResponse:
        return await service.receive(
            project_id,
            filename,
            request.headers.get("content-type", "").lower(),
            request.headers.get("content-length"),
            request.stream(),
        )

    return router
