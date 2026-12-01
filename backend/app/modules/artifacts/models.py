from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.retention import RetentionClass


class RegistrySource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^src_[0-9a-f]{32}$")
    path: str = Field(min_length=1, max_length=4096)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    created_at: datetime
    retention_class: RetentionClass


class RegistryArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^art_[0-9a-f]{32}$")
    job_id: str = Field(pattern=r"^job_[0-9a-f]{32}$")
    source_id: str | None = Field(default=None, pattern=r"^src_[0-9a-f]{32}$")
    kind: str = Field(min_length=1, max_length=64)
    stage: str = Field(min_length=1, max_length=64)
    path: str = Field(min_length=1, max_length=4096)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    created_at: datetime
    retention_class: RetentionClass | None


class RetentionTotal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retention_class: RetentionClass
    count: int = Field(ge=0)
    size_bytes: int = Field(ge=0)


class MissingArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^art_[0-9a-f]{32}$")
    path: str = Field(min_length=1, max_length=4096)
    reason: str = Field(pattern=r"^(missing|invalid_path)$")


class ArtifactRegistryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str
    artifact_ttl_days: int = Field(ge=1, le=3650)
    sources: list[RegistrySource]
    artifacts: list[RegistryArtifact]
    totals: list[RetentionTotal]
