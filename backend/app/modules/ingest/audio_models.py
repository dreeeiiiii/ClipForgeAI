from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.ingest.media_models import InspectionJobResponse

HexDigest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class AudioArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^art_[0-9a-f]{32}$")
    job_id: str = Field(pattern=r"^job_[0-9a-f]{32}$")
    source_id: str = Field(pattern=r"^src_[0-9a-f]{32}$")
    path: str
    sha256: HexDigest
    source_sha256: HexDigest
    cache_key: HexDigest
    profile: str
    size_bytes: int = Field(gt=0)
    duration_ms: int = Field(gt=0)
    sample_rate_hz: Literal[16000] = 16000
    channels: Literal[1] = 1
    sample_width_bytes: Literal[2] = 2


class AudioJobResponse(InspectionJobResponse):
    pass
