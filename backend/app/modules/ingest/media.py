from app.modules.ingest.media_models import InspectionJobResponse, SourceResponse
from app.ports.media import SourceInspectionStore


class SourceInspectionService:
    def __init__(self, store: SourceInspectionStore) -> None:
        self.store = store

    def get(self, source_id: str) -> SourceResponse:
        return SourceResponse.model_validate(self.store.get_source(source_id))

    def submit(self, source_id: str) -> InspectionJobResponse:
        job = self.store.enqueue_inspection(source_id)
        return InspectionJobResponse(
            job_id=job.id,
            project_id=job.project_id,
            source_id=source_id,
            status=job.status,
            cancel_requested=job.cancel_requested,
        )
