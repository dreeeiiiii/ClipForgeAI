from collections.abc import Callable

from fastapi import APIRouter, Depends

from app.modules.ingest.media_models import SourceId
from app.modules.ingest.proxy import ProxyService
from app.modules.ingest.proxy_models import ProxyArtifact, ProxyJobResponse


def proxy_router(get_service: Callable[[], ProxyService]) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sources", tags=["source proxy"])
    dependency = Depends(get_service)

    @router.post("/{source_id}/proxy", response_model=ProxyJobResponse, status_code=202)
    def generate(
        source_id: SourceId, service: ProxyService = dependency
    ) -> ProxyJobResponse:
        return service.submit(source_id)

    @router.get("/{source_id}/proxy", response_model=ProxyArtifact)
    def artifact(
        source_id: SourceId, service: ProxyService = dependency
    ) -> ProxyArtifact:
        return service.get(source_id)

    return router
