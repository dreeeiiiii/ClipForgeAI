"""Read-only, bounded ffprobe inspection of immutable local source files."""

import hashlib
import json
import os
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from typing import BinaryIO

from pydantic import BaseModel, Field

from app.adapters.workspace import PathValidationError, Workspace
from app.domain.errors.codes import ErrorCode
from app.domain.media import MediaError
from app.modules.ingest.media_models import AudioMetadata, MediaMetadata

OUTPUT_LIMIT = 262144
ERROR_LIMIT = 65536
SHOW_ENTRIES = (
    "program_version=version:format=format_name,duration:"
    "stream=index,codec_type,codec_name,width,height,avg_frame_rate,duration,sample_rate,channels,channel_layout:"
    "stream_disposition=attached_pic:stream_tags=rotate:stream_side_data=rotation"
)


class RotationData(BaseModel):
    rotation: float | None = Field(default=None, allow_inf_nan=False)


class ProbeStream(BaseModel):
    index: int = Field(ge=0)
    codec_type: str
    codec_name: str | None = None
    width: int | None = None
    height: int | None = None
    avg_frame_rate: str | None = Field(default=None, max_length=64)
    duration: str | None = Field(default=None, max_length=64)
    sample_rate: str | None = Field(default=None, max_length=32)
    channels: int | None = None
    channel_layout: str | None = Field(default=None, max_length=256)
    disposition: dict[str, int] = Field(default_factory=dict)
    tags: dict[str, str] = Field(default_factory=dict)
    side_data_list: list[RotationData] = Field(default_factory=list, max_length=64)


class ProbeFormat(BaseModel):
    format_name: str = Field(min_length=1, max_length=128)
    duration: str | None = Field(default=None, max_length=64)


class ProbeVersion(BaseModel):
    version: str = Field(min_length=1, max_length=256)


class ProbeDocument(BaseModel):
    streams: list[ProbeStream] = Field(max_length=64)
    format: ProbeFormat
    program_version: ProbeVersion


def parse_metadata(payload: bytes, sha256: str) -> MediaMetadata:
    try:
        document = ProbeDocument.model_validate(json.loads(payload))
        video = next(
            stream
            for stream in sorted(document.streams, key=lambda item: item.index)
            if stream.codec_type == "video"
            and not stream.disposition.get("attached_pic")
        )
        duration_source = (
            "format"
            if document.format.duration not in {None, "N/A"}
            else "video_stream"
        )
        duration_text = (
            document.format.duration if duration_source == "format" else video.duration
        )
        if duration_text is None:
            raise ValueError("Missing duration")
        seconds = Decimal(duration_text)
        if (
            not seconds.is_finite()
            or seconds <= 0
            or seconds > Decimal(9223372036854775807) / 1000
        ):
            raise ValueError("Invalid duration")
        duration_ms = max(
            1, int((seconds * 1000).to_integral_value(rounding=ROUND_HALF_UP))
        )
        fps, average = None, None
        if video.avg_frame_rate not in {None, "N/A", "0/0", "0/1"}:
            rate = Fraction(video.avg_frame_rate or "0")
            fps, average = float(rate), str(rate)
        rotation = next(
            (
                item.rotation
                for item in video.side_data_list
                if item.rotation is not None
            ),
            float(video.tags.get("rotate", "0")),
        )
        audio = [
            AudioMetadata.model_validate(
                {
                    "stream_index": item.index,
                    "codec": item.codec_name,
                    "sample_rate_hz": int(item.sample_rate)
                    if item.sample_rate not in {None, "N/A", "0"}
                    else None,
                    "channels": item.channels,
                    "channel_layout": item.channel_layout
                    if item.channel_layout not in {"", "unknown", "N/A"}
                    else None,
                }
            )
            for item in document.streams
            if item.codec_type == "audio"
        ]
        return MediaMetadata.model_validate(
            {
                "source_sha256": sha256,
                "probed_at": datetime.now(UTC),
                "probe_version": document.program_version.version,
                "format_name": document.format.format_name,
                "duration_ms": duration_ms,
                "duration_source": duration_source,
                "video_stream_index": video.index,
                "width": video.width,
                "height": video.height,
                "video_codec": video.codec_name,
                "fps": fps,
                "avg_frame_rate": average,
                "rotation_degrees": rotation,
                "audio": audio,
            }
        )
    except (
        ValueError,
        TypeError,
        InvalidOperation,
        ZeroDivisionError,
        StopIteration,
    ) as error:
        raise MediaError(ErrorCode.MEDIA_INVALID) from error


class FfprobeInspector:
    def __init__(self, workspace: Workspace, timeout: float, threads: int) -> None:
        self.workspace, self.timeout, self.threads = workspace, timeout, threads

    @staticmethod
    def _check(deadline: float, cancelled: Callable[[], bool]) -> None:
        if cancelled():
            raise MediaError(ErrorCode.IMPORT_CANCELLED)
        if time.monotonic() >= deadline:
            raise MediaError(ErrorCode.MEDIA_PROBE_TIMEOUT)

    def _hash(
        self, relative: str, size: int, deadline: float, cancelled: Callable[[], bool]
    ) -> str:
        path = self.workspace.resolve(relative)
        if path.stat().st_size != size:
            raise MediaError(ErrorCode.SOURCE_CHANGED)
        digest = hashlib.sha256()
        total = 0
        with path.open("rb") as stream:
            while True:
                self._check(deadline, cancelled)
                chunk = stream.read(1048576)
                if not chunk:
                    break
                total += len(chunk)
                if total > size:
                    raise MediaError(ErrorCode.SOURCE_CHANGED)
                digest.update(chunk)
        if total != size:
            raise MediaError(ErrorCode.SOURCE_CHANGED)
        return digest.hexdigest()

    def command(self, executable: str, path: Path) -> list[str]:
        return [
            executable,
            "-v",
            "error",
            "-max_alloc",
            "33554432",
            "-threads",
            str(self.threads),
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            "mov,matroska,webm,avi",
            "-enable_drefs",
            "0",
            "-probesize",
            "5242880",
            "-analyzeduration",
            "5000000",
            "-max_probe_packets",
            "2500",
            "-show_program_version",
            "-show_streams",
            "-show_format",
            "-show_entries",
            SHOW_ENTRIES,
            "-of",
            "json",
            "-i",
            str(path),
        ]

    def _run(
        self, argv: list[str], deadline: float, cancelled: Callable[[], bool]
    ) -> bytes:
        environment = {
            key: value
            for key, value in os.environ.items()
            if key.upper()
            in {
                "SYSTEMROOT",
                "SYSTEMDRIVE",
                "WINDIR",
                "PROGRAMDATA",
                "USERPROFILE",
                "LOCALAPPDATA",
                "APPDATA",
                "TEMP",
                "TMP",
                "PATH",
            }
        }
        child = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        stdout, stderr = bytearray(), bytearray()
        excessive = threading.Event()

        def collect(pipe: BinaryIO, target: bytearray, limit: int) -> None:
            try:
                while chunk := pipe.read(min(8192, limit - len(target) + 1)):
                    if len(target) + len(chunk) > limit:
                        excessive.set()
                        return
                    target.extend(chunk)
            except OSError:
                excessive.set()
            finally:
                pipe.close()

        assert child.stdout is not None and child.stderr is not None
        readers = [
            threading.Thread(
                target=collect, args=(child.stdout, stdout, OUTPUT_LIMIT), daemon=True
            ),
            threading.Thread(
                target=collect, args=(child.stderr, stderr, ERROR_LIMIT), daemon=True
            ),
        ]
        for reader in readers:
            reader.start()
        try:
            while child.poll() is None:
                self._check(deadline, cancelled)
                if excessive.wait(0.025):
                    raise MediaError(ErrorCode.MEDIA_PROBE_OUTPUT_LIMIT)
            for reader in readers:
                reader.join(timeout=2)
            self._check(deadline, cancelled)
            if excessive.is_set():
                raise MediaError(ErrorCode.MEDIA_PROBE_OUTPUT_LIMIT)
            if child.returncode != 0:
                raise MediaError(ErrorCode.MEDIA_INVALID)
            return bytes(stdout)
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=2)
            for reader in readers:
                reader.join(timeout=2)

    def inspect(
        self,
        relative_path: str,
        sha256: str,
        size_bytes: int,
        cancelled: Callable[[], bool],
    ) -> dict[str, object]:
        deadline = time.monotonic() + self.timeout
        try:
            path = self.workspace.resolve(relative_path)
            if self._hash(relative_path, size_bytes, deadline, cancelled) != sha256:
                raise MediaError(ErrorCode.SOURCE_CHANGED)
            executable = shutil.which("ffprobe")
            if executable is None:
                raise MediaError(ErrorCode.FFPROBE_UNAVAILABLE)
            metadata = parse_metadata(
                self._run(self.command(executable, path), deadline, cancelled), sha256
            )
            if self._hash(relative_path, size_bytes, deadline, cancelled) != sha256:
                raise MediaError(ErrorCode.SOURCE_CHANGED)
            return metadata.model_dump(mode="json")
        except PathValidationError as error:
            raise MediaError(ErrorCode.MEDIA_INVALID) from error
        except OSError as error:
            raise MediaError(ErrorCode.MEDIA_PROBE_FAILED) from error
