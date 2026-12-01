"""Bounded, streaming CPU preview-proxy generation; original media is read-only."""

import hashlib
import os
import re
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from uuid import uuid4

from app.adapters.ffprobe import FfprobeInspector, parse_metadata
from app.adapters.workspace import PathValidationError, Workspace
from app.domain.errors.codes import ErrorCode
from app.domain.jobs import Job
from app.domain.media import MediaError, SourceRecord
from app.domain.proxy import proxy_dimensions
from app.modules.ingest.media_models import MediaMetadata
from app.modules.ingest.proxy import proxy_input
from app.modules.ingest.proxy_models import ProxyArtifact
from app.ports.proxy import ProxyGenerator, ProxyStore


class FfmpegProxyGenerator(ProxyGenerator):
    def __init__(
        self,
        workspace: Workspace,
        store: ProxyStore,
        preview_height: int,
        timeout: float,
        threads: int,
        disk_floor: int,
    ) -> None:
        self.workspace, self.store = workspace, store
        self.preview_height, self.timeout = preview_height, timeout
        self.threads, self.disk_floor = threads, disk_floor
        self.prober = FfprobeInspector(workspace, timeout, threads)

    def _check(self, deadline: float, cancelled: Callable[[], bool]) -> None:
        if cancelled():
            raise MediaError(ErrorCode.IMPORT_CANCELLED)
        if time.monotonic() >= deadline:
            raise MediaError(ErrorCode.PROXY_GENERATION_TIMEOUT)

    def _hash(
        self, relative: str, deadline: float, cancelled: Callable[[], bool]
    ) -> tuple[str, int]:
        digest, size = hashlib.sha256(), 0
        with self.workspace.resolve(relative).open("rb") as stream:
            while True:
                self._check(deadline, cancelled)
                chunk = stream.read(1048576)
                if not chunk:
                    break
                size += len(chunk)
                digest.update(chunk)
        return digest.hexdigest(), size

    def _probe(
        self,
        relative: str,
        sha256: str,
        deadline: float,
        cancelled: Callable[[], bool],
    ) -> MediaMetadata:
        try:
            executable = shutil.which("ffprobe")
            if executable is None:
                raise MediaError(ErrorCode.FFPROBE_UNAVAILABLE)
            path = self.workspace.resolve(relative)
            payload = self.prober._run(
                self.prober.command(executable, path), deadline, cancelled
            )
            return parse_metadata(payload, sha256)
        except MediaError as error:
            if error.code in {
                ErrorCode.IMPORT_CANCELLED,
                ErrorCode.FFPROBE_UNAVAILABLE,
            }:
                raise
            if error.code in {
                ErrorCode.MEDIA_PROBE_TIMEOUT,
                ErrorCode.PROXY_GENERATION_TIMEOUT,
            }:
                raise MediaError(ErrorCode.PROXY_GENERATION_TIMEOUT) from error
            raise MediaError(ErrorCode.PROXY_GENERATION_FAILED) from error
        except (OSError, PathValidationError) as error:
            raise MediaError(ErrorCode.PROXY_GENERATION_FAILED) from error

    def _validate(
        self,
        relative: str,
        expected: tuple[int, int],
        source_duration_ms: int,
        sha256: str,
        deadline: float,
        cancelled: Callable[[], bool],
    ) -> tuple[int, int, int]:
        metadata = self._probe(relative, sha256, deadline, cancelled)
        if (metadata.width, metadata.height) != expected:
            raise MediaError(ErrorCode.PROXY_GENERATION_FAILED)
        if abs(metadata.duration_ms - source_duration_ms) > 1000:
            raise MediaError(ErrorCode.PROXY_GENERATION_FAILED)
        return metadata.width, metadata.height, metadata.duration_ms

    def command(
        self, executable: str, source: Path, output: Path, width: int, height: int
    ) -> list[str]:
        return [
            executable,
            "-nostdin",
            "-hide_banner",
            "-v",
            "error",
            "-n",
            "-xerror",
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
            "-i",
            str(source),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-filter_threads",
            str(self.threads),
            "-vf",
            f"scale={width}:{height}",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "28",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            "-threads",
            str(self.threads),
            "-f",
            "mp4",
            str(output),
        ]

    def _run(
        self, argv: list[str], deadline: float, cancelled: Callable[[], bool]
    ) -> None:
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
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            shell=False,
            env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        excessive = threading.Event()
        assert child.stderr is not None

        def drain() -> None:
            assert child.stderr is not None
            total = 0
            try:
                while chunk := child.stderr.read(4096):
                    total += len(chunk)
                    if total > 65536:
                        excessive.set()
                        break
            except OSError:
                excessive.set()
            finally:
                child.stderr.close()

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        try:
            while child.poll() is None:
                self._check(deadline, cancelled)
                if shutil.disk_usage(self.workspace.root).free < self.disk_floor:
                    raise MediaError(ErrorCode.DISK_LOW)
                if excessive.wait(0.05):
                    raise MediaError(ErrorCode.PROXY_GENERATION_FAILED)
            reader.join(timeout=2)
            self._check(deadline, cancelled)
            if excessive.is_set() or child.returncode != 0:
                raise MediaError(ErrorCode.PROXY_GENERATION_FAILED)
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=2)
            reader.join(timeout=2)

    def _display_dimensions(self, metadata: MediaMetadata) -> tuple[int, int]:
        if round(metadata.rotation_degrees) % 180 == 90:
            return metadata.height, metadata.width
        return metadata.width, metadata.height

    def generate(
        self, source: SourceRecord, job: Job, cancelled: Callable[[], bool]
    ) -> ProxyArtifact:
        deadline = time.monotonic() + self.timeout
        scratch_relative = "tmp/proxy_" + uuid4().hex + ".part"
        published_relative: str | None = None
        registered = False
        try:
            profile, key = proxy_input(source, self.preview_height)
            extension = PurePosixPath(source.path).suffix
            if (
                extension not in {".mp4", ".mov", ".mkv", ".webm", ".avi"}
                or re.fullmatch(r"prj_[A-Za-z0-9_-]{1,80}", source.project_id) is None
                or re.fullmatch(r"src_[0-9a-f]{32}", source.id) is None
                or source.path
                != f"projects/{source.project_id}/sources/{source.id}{extension}"
            ):
                raise MediaError(ErrorCode.MEDIA_INVALID)
            if self._hash(source.path, deadline, cancelled) != (
                source.sha256,
                source.size_bytes,
            ):
                raise MediaError(ErrorCode.SOURCE_CHANGED)
            source_metadata = MediaMetadata.model_validate(source.metadata)
            display_width, display_height = self._display_dimensions(source_metadata)
            target = proxy_dimensions(
                display_width, display_height, self.preview_height
            )
            cached = self.store.cached(source, key)
            if (
                cached is not None
                and cached.profile == profile
                and cached.path
                == f"projects/{source.project_id}/derived/preview_{cached.id}.mp4"
            ):
                try:
                    valid = self._hash(cached.path, deadline, cancelled) == (
                        cached.sha256,
                        cached.size_bytes,
                    )
                    if valid:
                        probed = self._validate(
                            cached.path,
                            (cached.width, cached.height),
                            source_metadata.duration_ms,
                            cached.sha256,
                            deadline,
                            cancelled,
                        )
                        valid = abs(probed[2] - cached.duration_ms) <= 1000
                except (OSError, PathValidationError):
                    valid = False
                except MediaError as error:
                    if error.code in {
                        ErrorCode.IMPORT_CANCELLED,
                        ErrorCode.PROXY_GENERATION_TIMEOUT,
                        ErrorCode.FFPROBE_UNAVAILABLE,
                    }:
                        raise
                    valid = False
                if valid:
                    if self._hash(source.path, deadline, cancelled) != (
                        source.sha256,
                        source.size_bytes,
                    ):
                        raise MediaError(ErrorCode.SOURCE_CHANGED)
                    self._check(deadline, cancelled)
                    self.store.publish(job, cached)
                    return cached
            executable = shutil.which("ffmpeg")
            if executable is None:
                raise MediaError(ErrorCode.FFMPEG_UNAVAILABLE)
            # Output-size sanity bound (twice the source plus slack), not a benchmark.
            limit = source.size_bytes * 2 + 65536
            if shutil.disk_usage(self.workspace.root).free < self.disk_floor + min(
                source.size_bytes, limit
            ):
                raise MediaError(ErrorCode.DISK_LOW)
            scratch = self.workspace.resolve(scratch_relative, write=True)
            self._run(
                self.command(
                    executable,
                    self.workspace.resolve(source.path),
                    scratch,
                    target[0],
                    target[1],
                ),
                deadline,
                cancelled,
            )
            width, height, duration_ms = self._validate(
                scratch_relative,
                target,
                source_metadata.duration_ms,
                source.sha256,
                deadline,
                cancelled,
            )
            digest, size = self._hash(scratch_relative, deadline, cancelled)
            if size <= 0 or size > limit:
                raise MediaError(ErrorCode.PROXY_GENERATION_FAILED)
            if self._hash(source.path, deadline, cancelled) != (
                source.sha256,
                source.size_bytes,
            ):
                raise MediaError(ErrorCode.SOURCE_CHANGED)
            artifact_id = "art_" + uuid4().hex
            relative = f"projects/{source.project_id}/derived/preview_{artifact_id}.mp4"
            destination = self.workspace.resolve(relative, write=True)
            destination.parent.mkdir(parents=True, exist_ok=True)
            self._check(deadline, cancelled)
            # Windows same-volume rename atomically refuses an existing destination.
            os.rename(self.workspace.resolve(scratch_relative, write=True), destination)
            published_relative = relative
            artifact = ProxyArtifact(
                id=artifact_id,
                job_id=job.id,
                source_id=source.id,
                path=relative,
                sha256=digest,
                source_sha256=source.sha256,
                cache_key=key,
                profile=profile,
                size_bytes=size,
                duration_ms=duration_ms,
                width=width,
                height=height,
            )
            self.store.publish(job, artifact)
            registered = True
            return artifact
        except (OSError, PathValidationError) as error:
            raise MediaError(ErrorCode.PROXY_GENERATION_FAILED) from error
        finally:
            # Only paths generated by this invocation can be removed; sources are never candidates.
            if published_relative is not None and not registered:
                self.workspace.resolve(published_relative, write=True).unlink(
                    missing_ok=True
                )
            self.workspace.resolve(scratch_relative, write=True).unlink(missing_ok=True)
