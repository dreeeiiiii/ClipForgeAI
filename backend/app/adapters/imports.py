from sqlalchemy import text

from app.adapters.jobs import SqliteJobStore
from app.domain.audio import AUDIO_EXTRACTION
from app.domain.errors.codes import ErrorCode
from app.domain.imports import YOUTUBE_IMPORT
from app.domain.jobs import Job
from app.domain.media import SOURCE_INSPECTION
from app.domain.proxy import PROXY_GENERATION
from app.domain.source_urls import SourceUrlError


class SqliteImportQueue:
    def __init__(self, jobs: SqliteJobStore) -> None:
        self.jobs = jobs

    def enqueue_import(self, project_id: str, payload: dict[str, object]) -> Job:
        try:
            job = self.jobs.enqueue(project_id, YOUTUBE_IMPORT, payload=payload)
        except ValueError as error:
            if str(error).startswith("QUEUE_FULL:"):
                raise SourceUrlError(ErrorCode.QUEUE_FULL) from error
            raise
        return job

    def import_status(self, job_id: str) -> dict[str, object]:
        with self.jobs.engine.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT j.id,j.project_id,j.status,j.cancel_requested,COALESCE(s.id,json_extract(j.input_json,'$.source_id')) AS source_id,"
                        "(SELECT json_extract(payload,'$.reason') FROM job_events "
                        "WHERE job_id=j.id AND type='job_failed' ORDER BY sequence DESC LIMIT 1) AS failure "
                        "FROM jobs j LEFT JOIN sources s ON s.job_id=j.id OR s.inspection_job_id=j.id "
                        "WHERE j.id=:id AND j.type IN (:type,:inspection,:audio,:proxy)"
                    ),
                    {
                        "id": job_id,
                        "type": YOUTUBE_IMPORT,
                        "inspection": SOURCE_INSPECTION,
                        "audio": AUDIO_EXTRACTION,
                        "proxy": PROXY_GENERATION,
                    },
                )
                .mappings()
                .first()
            )
        if row is None:
            raise SourceUrlError(ErrorCode.JOB_NOT_FOUND)
        return {
            "job_id": row["id"],
            "project_id": row["project_id"],
            "status": row["status"],
            "cancel_requested": bool(row["cancel_requested"]),
            "source_id": row["source_id"],
            "error_code": ErrorCode(row["failure"])
            if row["status"] == "failed"
            and row["failure"] in ErrorCode._value2member_map_
            else None,
        }

    def cancel_import(self, job_id: str) -> dict[str, object]:
        self.import_status(job_id)
        with self.jobs.engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            changed = connection.execute(
                text(
                    "UPDATE jobs SET cancel_requested=1 WHERE id=:id AND cancel_requested=0 "
                    "AND status IN ('queued','preflight','running','waiting_memory') "
                    "AND NOT EXISTS(SELECT 1 FROM sources WHERE job_id=:id)"
                    "AND NOT EXISTS(SELECT 1 FROM sources WHERE inspection_job_id=:id AND ingest_status='inspected')"
                ),
                {"id": job_id},
            )
            if changed.rowcount:
                self.jobs._event(
                    connection, job_id, "job_cancel_requested", {"actor": "user"}
                )
        return self.import_status(job_id)
