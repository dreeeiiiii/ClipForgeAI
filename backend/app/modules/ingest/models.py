from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.errors.codes import ErrorCode
from app.domain.imports import IMPORT_AUTHORIZATION_NOTICE, IMPORT_NOTICE_VERSION
from app.domain.jobs import JobStatus


class YoutubeImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["youtube"]
    url: str = Field(min_length=1, max_length=4096, strict=True)
    authorized: Literal[True]
    notice_version: Literal["2026-12-01-v1"]

    @field_validator("authorized", mode="before")
    @classmethod
    def explicit_acknowledgement(cls, value: object) -> object:
        if value is not True:
            raise ValueError("Explicit permission acknowledgement is required")
        return value


class ImportAuthorizationNotice(BaseModel):
    version: str = IMPORT_NOTICE_VERSION
    text: str = IMPORT_AUTHORIZATION_NOTICE


class ImportJobResponse(BaseModel):
    job_id: str
    project_id: str
    status: JobStatus
    cancel_requested: bool = False
    source_id: str | None = None
    error_code: ErrorCode | None = None


class YoutubeJobInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=1, max_length=4096)
    authorized: Literal[True]
    notice_version: Literal["2026-12-01-v1"]
    authorized_at: float


class UploadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    project_id: str
    kind: Literal["upload"]
    original_ref: str
    path: str
    sha256: str
    size_bytes: int
    media_type: str
    ingest_status: Literal["uploaded"]
    created_at: datetime
