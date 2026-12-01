import time
from threading import Event

from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.domain.errors.codes import ErrorCode
from app.domain.jobs import Job, JobStatus
from app.domain.media import MediaError
from app.modules.ingest.media_models import InspectionInput
from app.ports.proxy import ProxyGenerator


class ProxyGenerationHandler:
    def __init__(
        self,
        jobs: SqliteJobStore,
        sources: SqliteSourceInspectionStore,
        generator: ProxyGenerator,
    ) -> None:
        self.jobs, self.sources, self.generator = jobs, sources, generator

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
            if source.project_id != job.project_id:
                raise MediaError(ErrorCode.MEDIA_INVALID)
            transition(JobStatus.RUNNING)
            artifact = self.generator.generate(source, job, cancelled)
            # Artifact registration and the checkpoint are committed atomically by the store.
            transition(JobStatus.COMPLETED, artifact.id)
        except MediaError as error:
            transition(
                JobStatus.CANCELLED
                if error.code == ErrorCode.IMPORT_CANCELLED
                else JobStatus.FAILED,
                error.code.value,
            )
