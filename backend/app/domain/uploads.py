from dataclasses import dataclass
from datetime import datetime

from app.domain.errors.codes import ErrorCode


class UploadError(ValueError):
    def __init__(self, code: ErrorCode) -> None:
        self.code = code
        super().__init__(code.value)


@dataclass(frozen=True)
class UploadedSource:
    id: str
    project_id: str
    original_ref: str
    path: str
    sha256: str
    size_bytes: int
    media_type: str
    created_at: datetime
    kind: str = "upload"
    ingest_status: str = "uploaded"
