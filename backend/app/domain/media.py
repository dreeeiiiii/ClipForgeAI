from dataclasses import dataclass
from datetime import datetime

from app.domain.errors.codes import ErrorCode

SOURCE_INSPECTION = "inspect_source"


class MediaError(ValueError):
    def __init__(self, code: ErrorCode) -> None:
        self.code = code
        super().__init__(code.value)


@dataclass(frozen=True)
class SourceRecord:
    id: str
    project_id: str
    kind: str
    original_ref: str
    path: str
    sha256: str
    size_bytes: int
    media_type: str
    ingest_status: str
    created_at: datetime
    duration_ms: int | None
    width: int | None
    height: int | None
    video_codec: str | None
    fps: float | None
    metadata: dict[str, object] | None
    inspection_job_id: str | None
    inspection_status: str | None
    inspection_error: str | None
