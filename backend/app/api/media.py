from collections.abc import Callable

from fastapi import APIRouter, Depends

from app.modules.ingest.media import SourceInspectionService
from app.modules.ingest.media_models import (
    InspectionJobResponse,
    SourceId,
    SourceResponse,
)


def media_router(get_service: Callable[[], SourceInspectionService]) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sources", tags=["source metadata"])
    dependency = Depends(get_service)

    @router.get("/{source_id}", response_model=SourceResponse)
    def detail(
        source_id: SourceId, service: SourceInspectionService = dependency
    ) -> SourceResponse:
        return service.get(source_id)

    @router.post(
        "/{source_id}/inspect", response_model=InspectionJobResponse, status_code=202
    )
    def inspect(
        source_id: SourceId, service: SourceInspectionService = dependency
    ) -> InspectionJobResponse:
        return service.submit(source_id)

    return router
