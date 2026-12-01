from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.domain.errors.codes import ErrorCode
from app.domain.jobs import JobStatus

SourceId = Annotated[str, StringConstraints(pattern=r"^src_[0-9a-f]{32}$")]
CodecName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]{1,64}$")]


class AudioMetadata(BaseModel):
    stream_index: int = Field(ge=0)
    codec: CodecName
    sample_rate_hz: int | None = Field(default=None, gt=0, le=768000)
    channels: int | None = Field(default=None, gt=0, le=64)
    channel_layout: str | None = Field(default=None, max_length=256)


class MediaMetadata(BaseModel):
    schema_version: Literal["1"] = "1"
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    probed_at: datetime
    probe_version: str = Field(min_length=1, max_length=256)
    format_name: str = Field(min_length=1, max_length=128)
    duration_ms: int = Field(gt=0, le=9223372036854775807)
    duration_source: Literal["format", "video_stream"]
    video_stream_index: int = Field(ge=0)
    width: int = Field(gt=0, le=16384)
    height: int = Field(gt=0, le=16384)
    video_codec: CodecName
    fps: float | None = Field(default=None, gt=0, le=1000, allow_inf_nan=False)
    avg_frame_rate: str | None = Field(default=None, max_length=64)
    rotation_degrees: float = Field(default=0, ge=-360, le=360, allow_inf_nan=False)
    audio: list[AudioMetadata] = Field(default_factory=list, max_length=64)


class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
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
    metadata: MediaMetadata | None
    inspection_job_id: str | None
    inspection_status: JobStatus | None
    inspection_error: ErrorCode | None


class InspectionJobResponse(BaseModel):
    job_id: str
    project_id: str
    source_id: str
    status: JobStatus
    cancel_requested: bool = False
    error_code: ErrorCode | None = None


class InspectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: SourceId
