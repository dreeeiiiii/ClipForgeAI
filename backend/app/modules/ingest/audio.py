from pydantic import ValidationError

from app.domain.audio import audio_cache_key
from app.domain.errors.codes import ErrorCode
from app.domain.media import MediaError, SourceRecord
from app.modules.ingest.audio_models import AudioArtifact, AudioJobResponse
from app.modules.ingest.media_models import MediaMetadata
from app.ports.audio import AudioStore


def audio_input(source: SourceRecord) -> tuple[int, str]:
    if (
        source.ingest_status != "inspected"
        or source.inspection_status != "completed"
        or source.metadata is None
    ):
        raise MediaError(ErrorCode.AUDIO_NOT_READY)
    try:
        metadata = MediaMetadata.model_validate(source.metadata)
    except ValidationError as error:
        raise MediaError(ErrorCode.AUDIO_NOT_READY) from error
    if metadata.source_sha256 != source.sha256:
        raise MediaError(ErrorCode.SOURCE_CHANGED)
    if not metadata.audio:
        raise MediaError(ErrorCode.AUDIO_MISSING)
    index = min(item.stream_index for item in metadata.audio)
    return index, audio_cache_key(source.sha256, index)


class AudioService:
    def __init__(self, store: AudioStore) -> None:
        self.store = store

    def get(self, source_id: str) -> AudioArtifact:
        return self.store.result(source_id)

    def submit(self, source_id: str) -> AudioJobResponse:
        job = self.store.enqueue(source_id)
        return AudioJobResponse(
            job_id=job.id,
            project_id=job.project_id,
            source_id=source_id,
            status=job.status,
            cancel_requested=job.cancel_requested,
        )
