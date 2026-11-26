from typing import Literal

from pydantic import BaseModel, Field


class CpuInfo(BaseModel):
    model: str
    physical_cores: int | None
    logical_threads: int
    architecture: str


class MemoryInfo(BaseModel):
    total_bytes: int
    available_bytes: int
    commit_limit_bytes: int
    commit_available_bytes: int
    page_file_bytes: int | None = None
    shared_gpu_usage_bytes: int | None = None


class GpuInfo(BaseModel):
    name: str
    memory_kind: str
    adapter_reported_dedicated_bytes: int | None
    dedicated_vram_bytes: int | None
    shared_memory_bytes: int | None
    note: str


class StorageInfo(BaseModel):
    path: str
    free_bytes: int
    total_bytes: int


class FfmpegInfo(BaseModel):
    path: str | None
    version: str | None
    build_configuration: str | None
    libass: bool
    libx264: bool
    libx265: bool
    hwaccels: list[str]
    encoders: dict[str, Literal["available", "present_unverified", "absent"]]


class ModelInfo(BaseModel):
    name: str = Field(max_length=256)
    size_bytes: int = Field(ge=0)
    default: bool = False


class OllamaInfo(BaseModel):
    reachable: bool
    version: str | None
    models: list[ModelInfo]
    resident_models: list[ModelInfo]
    models_known: bool
    residency_known: bool


class ResourceSnapshot(BaseModel):
    captured_at: str
    memory: MemoryInfo
    storage: list[StorageInfo]
    ollama: OllamaInfo
    queued_jobs: int = 0
    warnings: list[str]


class Diagnostics(ResourceSnapshot):
    cpu: CpuInfo
    gpu: list[GpuInfo]
    ffmpeg: FfmpegInfo
    os: str
    recommended_profile: Literal["low-resource", "balanced", "performance"]
