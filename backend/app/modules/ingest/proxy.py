from pydantic import ValidationError

from app.domain.errors.codes import ErrorCode
from app.domain.media import MediaError, SourceRecord
from app.domain.proxy import proxy_cache_key, proxy_profile
from app.modules.ingest.media_models import MediaMetadata
from app.modules.ingest.proxy_models import ProxyArtifact, ProxyJobResponse
from app.ports.proxy import ProxyStore


def proxy_input(source: SourceRecord, preview_height: int) -> tuple[str, str]:
    if (
        source.ingest_status != "inspected"
        or source.inspection_status != "completed"
        or source.metadata is None
    ):
        raise MediaError(ErrorCode.PROXY_NOT_READY)
    try:
        metadata = MediaMetadata.model_validate(source.metadata)
    except ValidationError as error:
        raise MediaError(ErrorCode.PROXY_NOT_READY) from error
    if metadata.source_sha256 != source.sha256:
        raise MediaError(ErrorCode.SOURCE_CHANGED)
    if metadata.width <= 0 or metadata.height <= 0 or metadata.duration_ms <= 0:
        raise MediaError(ErrorCode.MEDIA_INVALID)
    profile = proxy_profile(preview_height)
    return profile, proxy_cache_key(source.sha256, profile)


class ProxyService:
    def __init__(self, store: ProxyStore, preview_height: int) -> None:
        self.store, self.preview_height = store, preview_height

    def get(self, source_id: str) -> ProxyArtifact:
        return self.store.result(source_id)

    def submit(self, source_id: str) -> ProxyJobResponse:
        job = self.store.enqueue(source_id)
        return ProxyJobResponse(
            job_id=job.id,
            project_id=job.project_id,
            source_id=source_id,
            status=job.status,
            cancel_requested=job.cancel_requested,
        )
