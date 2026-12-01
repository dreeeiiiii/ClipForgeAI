"""Validated environment configuration; constructing settings performs no I/O writes."""

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="forbid",
        populate_by_name=True,
        frozen=True,
    )
    host: Literal["127.0.0.1", "localhost"] = Field("127.0.0.1", alias="CLIPFORGE_HOST")
    port: int = Field(8000, ge=1, le=65535, alias="CLIPFORGE_PORT")
    data_dir: Path = Field(Path("data"), alias="CLIPFORGE_DATA_DIR")
    ollama_host: str = Field("http://127.0.0.1:11434", alias="OLLAMA_HOST")
    ai_model: str = Field("qwen3:1.7b", min_length=1, max_length=128, alias="AI_MODEL")
    ai_ctx_tokens: int = Field(3072, ge=512, le=4096, alias="AI_CTX_TOKENS")
    whisper_model: Literal["base", "small"] = Field("base", alias="WHISPER_MODEL")
    whisper_compute: Literal["int8"] = Field("int8", alias="WHISPER_COMPUTE")
    ffmpeg_threads: int = Field(4, ge=1, alias="FFMPEG_THREADS")
    whisper_threads: int = Field(2, ge=1, le=4, alias="WHISPER_THREADS")
    render_profile: Literal["vertical_1080", "vertical_720"] = Field(
        "vertical_1080", alias="RENDER_PROFILE"
    )
    preview_height: int = Field(854, ge=2, le=1920, alias="PREVIEW_HEIGHT")
    # Initial ESTIMATE; the live stage gate must add its measured/estimated need.
    system_safety_reserve_bytes: int = Field(
        1610612736, gt=0, alias="SYSTEM_SAFETY_RESERVE_BYTES"
    )
    tmp_ttl_minutes: int = Field(60, ge=1, le=10080, alias="TMP_TTL_MINUTES")
    max_queued_jobs: int = Field(5, ge=1, le=100, alias="MAX_QUEUED_JOBS")
    max_upload_bytes: int = Field(2147483648, gt=0, alias="MAX_UPLOAD_BYTES")
    disk_floor_bytes: int = Field(5368709120, ge=0, alias="DISK_FLOOR_BYTES")
    import_timeout_seconds: int = Field(
        1800, ge=10, le=7200, alias="IMPORT_TIMEOUT_SECONDS"
    )
    probe_timeout_seconds: int = Field(30, ge=1, le=120, alias="PROBE_TIMEOUT_SECONDS")
    audio_timeout_seconds: int = Field(
        1800, ge=1, le=7200, alias="AUDIO_TIMEOUT_SECONDS"
    )
    proxy_timeout_seconds: int = Field(
        1800, ge=1, le=7200, alias="PROXY_TIMEOUT_SECONDS"
    )
    # Q-13 proposed default; applied by later cleanup flows (P8-05), never by P2-08.
    artifact_ttl_days: int = Field(30, ge=1, le=3650, alias="ARTIFACT_TTL_DAYS")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        "INFO", alias="LOG_LEVEL"
    )

    @field_validator("ai_model")
    @classmethod
    def safe_default_model(cls, value: str) -> str:
        if value.lower().startswith(("qwen3:8b", "qwen3-coder")):
            raise ValueError(
                "8B and qwen3-coder cannot be configured as default models on this hardware"
            )
        return value

    @field_validator("data_dir")
    @classmethod
    def absolute_data_dir(cls, value: Path) -> Path:
        return Path(os.path.abspath(REPOSITORY_ROOT / value))

    @field_validator("ollama_host")
    @classmethod
    def local_ollama(cls, value: str) -> str:
        from urllib.parse import urlsplit

        url = urlsplit(value)
        if (
            url.scheme != "http"
            or url.hostname not in {"localhost", "127.0.0.1"}
            or url.username is not None
            or url.password is not None
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
        ):
            raise ValueError("OLLAMA_HOST must be a loopback HTTP origin")
        if url.port is not None and not 1 <= url.port <= 65535:
            raise ValueError("OLLAMA_HOST has an invalid port")
        return value.rstrip("/")

    @field_validator("ffmpeg_threads")
    @classmethod
    def leave_cpu_headroom(cls, value: int) -> int:
        limit = max(1, (os.cpu_count() or 1) - 2)
        if value > limit:
            raise ValueError(
                f"FFMPEG_THREADS must be at most {limit} to leave CPU headroom"
            )
        return value

    @field_validator("preview_height")
    @classmethod
    def even_height(cls, value: int) -> int:
        if value % 2:
            raise ValueError("PREVIEW_HEIGHT must be even")
        return value
