import time

from app.domain.imports import youtube_video_url
from app.modules.ingest.models import (
    ImportJobResponse,
    YoutubeImportRequest,
    YoutubeJobInput,
)
from app.ports.imports import ImportQueue


class YoutubeImportService:
    def __init__(self, queue: ImportQueue) -> None:
        self.queue = queue

    def submit(
        self, project_id: str, request: YoutubeImportRequest
    ) -> ImportJobResponse:
        url = youtube_video_url(request.url)
        job = self.queue.enqueue_import(
            project_id,
            YoutubeJobInput(
                url=url,
                authorized=True,
                notice_version=request.notice_version,
                authorized_at=time.time(),
            ).model_dump(mode="json"),
        )
        return ImportJobResponse(
            job_id=job.id, project_id=job.project_id, status=job.status
        )

    def status(self, job_id: str) -> ImportJobResponse:
        return ImportJobResponse.model_validate(self.queue.import_status(job_id))

    def cancel(self, job_id: str) -> ImportJobResponse:
        return ImportJobResponse.model_validate(self.queue.cancel_import(job_id))
