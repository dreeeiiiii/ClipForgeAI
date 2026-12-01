"""Bounded, streaming CPU audio extraction; original media is read-only."""

import hashlib
import os
import re
import shutil
import subprocess
import threading
import time
import wave
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from uuid import uuid4

from app.adapters.workspace import PathValidationError, Workspace
from app.domain.audio import AUDIO_PROFILE
from app.domain.errors.codes import ErrorCode
from app.domain.jobs import Job
from app.domain.media import MediaError, SourceRecord
from app.modules.ingest.audio import audio_input
from app.modules.ingest.audio_models import AudioArtifact
from app.ports.audio import AudioExtractor, AudioStore


class FfmpegAudioExtractor(AudioExtractor):
    def __init__(
        self,
        workspace: Workspace,
        store: AudioStore,
        timeout: float,
        threads: int,
        disk_floor: int,
    ) -> None:
        self.workspace, self.store = workspace, store
        self.timeout, self.threads, self.disk_floor = timeout, threads, disk_floor

    def _check(self, deadline: float, cancelled: Callable[[], bool]) -> None:
        if cancelled():
            raise MediaError(ErrorCode.IMPORT_CANCELLED)
        if time.monotonic() >= deadline:
            raise MediaError(ErrorCode.AUDIO_EXTRACTION_TIMEOUT)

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

    def _validate(
        self, relative: str, deadline: float, cancelled: Callable[[], bool]
    ) -> int:
        with wave.open(str(self.workspace.resolve(relative)), "rb") as audio:
            if (
                audio.getnchannels(),
                audio.getsampwidth(),
                audio.getframerate(),
                audio.getcomptype(),
            ) != (1, 2, 16000, "NONE"):
                raise MediaError(ErrorCode.AUDIO_EXTRACTION_FAILED)
            frames = audio.getnframes()
            if frames <= 0:
                raise MediaError(ErrorCode.AUDIO_EXTRACTION_FAILED)
            # Verify the complete data chunk, without loading the recording into memory.
            remaining = frames * 2
            while remaining:
                self._check(deadline, cancelled)
                chunk = audio.readframes(min(524288, remaining // 2))
                if not chunk or len(chunk) > remaining:
                    raise MediaError(ErrorCode.AUDIO_EXTRACTION_FAILED)
                remaining -= len(chunk)
            return max(1, round(frames * 1000 / 16000))

    def command(
        self, executable: str, source: Path, output: Path, index: int, limit: int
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
            f"0:{index}",
            "-vn",
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-filter_threads",
            str(self.threads),
            "-af",
            "aformat=channel_layouts=mono,loudnorm=I=-23:TP=-2:LRA=7",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            "-threads",
            str(self.threads),
            "-fs",
            str(limit),
            "-f",
            "wav",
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
                    raise MediaError(ErrorCode.AUDIO_EXTRACTION_FAILED)
            reader.join(timeout=2)
            self._check(deadline, cancelled)
            if excessive.is_set() or child.returncode != 0:
                raise MediaError(ErrorCode.AUDIO_EXTRACTION_FAILED)
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=2)
            reader.join(timeout=2)

    def extract(
        self, source: SourceRecord, job: Job, cancelled: Callable[[], bool]
    ) -> AudioArtifact:
        deadline = time.monotonic() + self.timeout
        scratch_relative = "tmp/audio_" + uuid4().hex + ".part"
        published_relative: str | None = None
        registered = False
        try:
            index, key = audio_input(source)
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
            cached = self.store.cached(source, key)
            if (
                cached is not None
                and cached.profile == AUDIO_PROFILE
                and cached.path
                == f"projects/{source.project_id}/derived/audio_{cached.id}.wav"
            ):
                try:
                    valid = self._hash(cached.path, deadline, cancelled) == (
                        cached.sha256,
                        cached.size_bytes,
                    )
                    valid = (
                        valid
                        and self._validate(cached.path, deadline, cancelled)
                        == cached.duration_ms
                    )
                except (OSError, wave.Error, EOFError, PathValidationError):
                    valid = False
                except MediaError as error:
                    if error.code != ErrorCode.AUDIO_EXTRACTION_FAILED:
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
            # PCM output accounting, not a memory/performance estimate. Refuse RIFF overflow.
            limit = ((source.duration_ms or 0) + 1000) * 32 + 4096
            if limit > 4294960000:
                raise MediaError(ErrorCode.AUDIO_EXTRACTION_FAILED)
            if shutil.disk_usage(self.workspace.root).free < self.disk_floor + limit:
                raise MediaError(ErrorCode.DISK_LOW)
            scratch = self.workspace.resolve(scratch_relative, write=True)
            self._run(
                self.command(
                    executable,
                    self.workspace.resolve(source.path),
                    scratch,
                    index,
                    limit,
                ),
                deadline,
                cancelled,
            )
            duration = self._validate(scratch_relative, deadline, cancelled)
            digest, size = self._hash(scratch_relative, deadline, cancelled)
            if size >= limit or duration > (source.duration_ms or 0) + 1000:
                raise MediaError(ErrorCode.AUDIO_EXTRACTION_FAILED)
            if self._hash(source.path, deadline, cancelled) != (
                source.sha256,
                source.size_bytes,
            ):
                raise MediaError(ErrorCode.SOURCE_CHANGED)
            artifact_id = "art_" + uuid4().hex
            relative = f"projects/{source.project_id}/derived/audio_{artifact_id}.wav"
            destination = self.workspace.resolve(relative, write=True)
            destination.parent.mkdir(parents=True, exist_ok=True)
            self._check(deadline, cancelled)
            # Windows same-volume rename atomically refuses an existing destination.
            # It also avoids a crash leaving scratch/derived hard links to one inode.
            os.rename(self.workspace.resolve(scratch_relative, write=True), destination)
            published_relative = relative
            artifact = AudioArtifact(
                id=artifact_id,
                job_id=job.id,
                source_id=source.id,
                path=relative,
                sha256=digest,
                source_sha256=source.sha256,
                cache_key=key,
                profile=AUDIO_PROFILE,
                size_bytes=size,
                duration_ms=duration,
            )
            self.store.publish(job, artifact)
            registered = True
            return artifact
        except (OSError, wave.Error, EOFError, PathValidationError) as error:
            raise MediaError(ErrorCode.AUDIO_EXTRACTION_FAILED) from error
        finally:
            # Only paths generated by this invocation can be removed; sources are never candidates.
            if published_relative is not None and not registered:
                self.workspace.resolve(published_relative, write=True).unlink(
                    missing_ok=True
                )
            self.workspace.resolve(scratch_relative, write=True).unlink(missing_ok=True)
