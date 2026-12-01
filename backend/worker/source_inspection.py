import re
import time
from pathlib import PurePosixPath
from threading import Event

from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.domain.errors.codes import ErrorCode
from app.domain.jobs import Job, JobStatus
from app.domain.media import MediaError
from app.modules.ingest.media_models import InspectionInput, MediaMetadata
from app.ports.media import MediaInspector


class SourceInspectionHandler:
    def __init__(
        self,
        jobs: SqliteJobStore,
        sources: SqliteSourceInspectionStore,
        inspector: MediaInspector,
    ) -> None:
        self.jobs, self.sources, self.inspector = jobs, sources, inspector

    def __call__(self, job: Job, stopped: Event) -> None:
        request = InspectionInput.model_validate(job.input)

        def transition(status: JobStatus, reason: str = "") -> None:
            self.jobs.transition(
                job.id, status, actor="worker", worker_id=job.worker_id, reason=reason
            )

        def cancelled() -> bool:
            current = self.jobs.get(job.id)
            return (
                stopped.is_set()
                or current.cancel_requested
                or current.worker_id != job.worker_id
                or current.lease_expires_at is None
                or current.lease_expires_at <= time.time()
            )

        try:
            if cancelled():
                raise MediaError(ErrorCode.IMPORT_CANCELLED)
            source = self.sources.get_source(request.source_id)
            extension = PurePosixPath(source.path).suffix
            if (
                extension not in {".mp4", ".mov", ".avi", ".mkv", ".webm"}
                or re.fullmatch(r"prj_[A-Za-z0-9_-]{1,80}", source.project_id) is None
                or source.path
                != f"projects/{source.project_id}/sources/{source.id}{extension}"
            ):
                raise MediaError(ErrorCode.MEDIA_INVALID)
            transition(JobStatus.RUNNING)
            metadata = MediaMetadata.model_validate(
                self.inspector.inspect(
                    source.path, source.sha256, source.size_bytes, cancelled
                )
            )
            self.sources.persist_metadata(
                source.id, job, metadata.model_dump(mode="json")
            )
            transition(JobStatus.CHECKPOINTING)
            transition(JobStatus.COMPLETED, source.id)
        except MediaError as error:
            self.sources.mark_failed(request.source_id, job)
            transition(
                JobStatus.CANCELLED
                if error.code == ErrorCode.IMPORT_CANCELLED
                else JobStatus.FAILED,
                error.code.value,
            )
