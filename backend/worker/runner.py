"""Dedicated worker lifecycle. No media stage handlers are registered in Phase 1."""

import logging
import msvcrt
import signal
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Thread
from uuid import uuid4

from app.adapters.ffprobe import FfprobeInspector
from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.database import create_database, verify_database
from app.domain.imports import YOUTUBE_IMPORT
from app.domain.jobs import ACTIVE, Job, JobStatus
from app.domain.media import SOURCE_INSPECTION
from app.ports.jobs import JobStore

from worker.source_inspection import SourceInspectionHandler

logger = logging.getLogger(__name__)
Handler = Callable[[Job, Event], None]


@contextmanager
def worker_lock(path: Path) -> Iterator[None]:
    # Windows releases this lock automatically if the process crashes.
    with path.open("a+b") as lock:
        if path.stat().st_size == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError(
                "Another ClipForge worker already owns this workspace"
            ) from error
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


class Worker:
    def __init__(
        self,
        store: JobStore,
        lock_path: Path,
        *,
        handlers: Mapping[str, Handler] | None = None,
        poll_seconds: float = 1,
        lease_seconds: float = 30,
        heartbeat_seconds: float = 5,
        cleanup: Callable[[int], int] | None = None,
        tmp_ttl_minutes: int = 60,
    ) -> None:
        if not 0 < heartbeat_seconds < lease_seconds or poll_seconds <= 0:
            raise ValueError(
                "Worker intervals must be positive; heartbeat must precede lease expiry"
            )
        self.store = store
        self.lock_path = lock_path
        self.handlers = dict(handlers or {})
        self.poll_seconds = poll_seconds
        self.lease_seconds = lease_seconds
        self.heartbeat_seconds = heartbeat_seconds
        self.cleanup = cleanup
        self.tmp_ttl_minutes = tmp_ttl_minutes
        self.worker_id = "worker_" + uuid4().hex
        self.stop = Event()

    def run(self) -> None:
        with worker_lock(self.lock_path):
            self.store.reconcile()
            if self.cleanup is not None:
                self.cleanup(self.tmp_ttl_minutes)
            try:
                while not self.stop.is_set():
                    job = self.store.claim(self.worker_id, ttl=self.lease_seconds)
                    if job is None:
                        # A crashed worker's lease may expire after this worker starts.
                        self.store.reconcile()
                        self.stop.wait(self.poll_seconds)
                        continue
                    self._run_job(job)
            finally:
                if self.cleanup is not None:
                    self.cleanup(0)

    def _run_job(self, job: Job) -> None:
        finished = Event()
        lease_lost = Event()

        def heartbeat() -> None:
            while not finished.wait(self.heartbeat_seconds):
                try:
                    if self.store.heartbeat(
                        job.id, self.worker_id, ttl=self.lease_seconds
                    ):
                        continue
                except Exception:
                    logger.exception("Worker heartbeat failed for job %s", job.id)
                lease_lost.set()
                self.stop.set()
                return

        thread = Thread(target=heartbeat, name="clipforge-heartbeat", daemon=True)
        thread.start()
        try:
            handler = self.handlers.get(job.type)
            if handler is None:
                self.store.transition(
                    job.id,
                    JobStatus.FAILED,
                    actor="worker",
                    worker_id=self.worker_id,
                    reason="CAPABILITY: pipeline stage handlers are not implemented in Phase 1",
                )
                return
            handler(job, self.stop)
            if not lease_lost.is_set() and self.store.get(job.id).status in ACTIVE:
                self.store.transition(
                    job.id,
                    JobStatus.CANCELLED if self.stop.is_set() else JobStatus.FAILED,
                    actor="worker",
                    worker_id=self.worker_id,
                    reason="Worker stopped"
                    if self.stop.is_set()
                    else "Handler returned without a validated completion",
                )
        except Exception:
            logger.exception("Worker handler failed for job %s", job.id)
            if not lease_lost.is_set():
                current = self.store.get(job.id)
                if current.status in ACTIVE:
                    self.store.transition(
                        job.id,
                        JobStatus.FAILED,
                        actor="worker",
                        worker_id=self.worker_id,
                        reason="Worker handler failed; inspect local logs",
                    )
        finally:
            finished.set()
            thread.join(timeout=self.heartbeat_seconds + 5)


def verify_registered_artifacts(
    store: SqliteJobStore, workspace: Workspace
) -> list[str]:
    """Report registered artifacts whose files are missing; never delete (STORAGE §5)."""
    from app.adapters.artifacts import SqliteArtifactRegistry

    missing = SqliteArtifactRegistry(store, workspace).verify_missing()
    for entry in missing:
        logger.warning(
            "Registered artifact unavailable (%s): %s (%s)",
            entry.reason,
            entry.id,
            entry.path,
        )
    return [entry.id for entry in missing]


def main() -> None:
    from app.adapters.audio import SqliteAudioStore
    from app.adapters.ffmpeg_audio import FfmpegAudioExtractor
    from app.adapters.ffmpeg_proxy import FfmpegProxyGenerator
    from app.adapters.proxy import SqliteProxyStore
    from app.domain.audio import AUDIO_EXTRACTION
    from app.domain.proxy import PROXY_GENERATION

    from worker.audio_extraction import AudioExtractionHandler
    from worker.proxy_generation import ProxyGenerationHandler

    settings = Settings()
    logging.basicConfig(level=settings.log_level)
    workspace = Workspace(settings.data_dir)
    workspace.initialize()
    engine = create_database(workspace.resolve("clipforge.db", write=True))
    try:
        verify_database(engine)
        from worker.youtube_import import YoutubeImportHandler

        store = SqliteJobStore(engine, settings.max_queued_jobs)
        verify_registered_artifacts(store, workspace)
        worker = Worker(
            store,
            workspace.resolve("worker.lock", write=True),
            handlers={
                AUDIO_EXTRACTION: AudioExtractionHandler(
                    store,
                    SqliteSourceInspectionStore(store),
                    FfmpegAudioExtractor(
                        workspace,
                        SqliteAudioStore(store),
                        settings.audio_timeout_seconds,
                        settings.ffmpeg_threads,
                        settings.disk_floor_bytes,
                    ),
                ),
                PROXY_GENERATION: ProxyGenerationHandler(
                    store,
                    SqliteSourceInspectionStore(store),
                    FfmpegProxyGenerator(
                        workspace,
                        SqliteProxyStore(store, settings.preview_height),
                        settings.preview_height,
                        settings.proxy_timeout_seconds,
                        settings.ffmpeg_threads,
                        settings.disk_floor_bytes,
                    ),
                ),
                YOUTUBE_IMPORT: YoutubeImportHandler(store, settings),
                SOURCE_INSPECTION: SourceInspectionHandler(
                    store,
                    SqliteSourceInspectionStore(store),
                    FfprobeInspector(
                        workspace,
                        settings.probe_timeout_seconds,
                        settings.ffmpeg_threads,
                    ),
                ),
            },
            cleanup=lambda ttl: workspace.cleanup_tmp(ttl),
            tmp_ttl_minutes=settings.tmp_ttl_minutes,
        )

        def shutdown(signum: int, frame: object) -> None:
            worker.stop.set()

        signal.signal(signal.SIGINT, shutdown)
        signal.signal(signal.SIGTERM, shutdown)
        if hasattr(signal, "SIGBREAK"):
            signal.signal(signal.SIGBREAK, shutdown)
        worker.run()
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
