from collections.abc import Callable

from fastapi import APIRouter, Depends

from app.modules.ingest.audio import AudioService
from app.modules.ingest.audio_models import AudioArtifact, AudioJobResponse
from app.modules.ingest.media_models import SourceId


def audio_router(get_service: Callable[[], AudioService]) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sources", tags=["source audio"])
    dependency = Depends(get_service)

    @router.post("/{source_id}/audio", response_model=AudioJobResponse, status_code=202)
    def extract(
        source_id: SourceId, service: AudioService = dependency
    ) -> AudioJobResponse:
        return service.submit(source_id)

    @router.get("/{source_id}/audio", response_model=AudioArtifact)
    def artifact(
        source_id: SourceId, service: AudioService = dependency
    ) -> AudioArtifact:
        return service.get(source_id)

    return router
