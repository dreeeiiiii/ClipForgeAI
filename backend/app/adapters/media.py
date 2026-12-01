import json
import time
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import Connection, text

from app.adapters.jobs import SqliteJobStore
from app.domain.errors.codes import ErrorCode
from app.domain.jobs import Job
from app.domain.media import SOURCE_INSPECTION, MediaError, SourceRecord


class SqliteSourceInspectionStore:
    def __init__(self, jobs: SqliteJobStore) -> None:
        self.jobs = jobs

    @staticmethod
    def _read(connection: Connection, source_id: str) -> SourceRecord:
        row = (
            connection.execute(
                text(
                    "SELECT s.*,j.status AS inspection_status,"
                    "(SELECT json_extract(payload,'$.reason') FROM job_events WHERE job_id=j.id "
                    "AND type='job_failed' ORDER BY sequence DESC LIMIT 1) AS inspection_error "
                    "FROM sources s JOIN projects p ON p.id=s.project_id "
                    "LEFT JOIN jobs j ON j.id=s.inspection_job_id WHERE s.id=:id AND p.deleted_at IS NULL"
                ),
                {"id": source_id},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise MediaError(ErrorCode.SOURCE_NOT_FOUND)
        return SourceRecord(
            id=row["id"],
            project_id=row["project_id"],
            kind=row["kind"],
            original_ref=row["original_ref"],
            path=row["path"],
            sha256=row["sha256"],
            size_bytes=row["size_bytes"],
            media_type=row["media_type"],
            ingest_status=row["ingest_status"],
            created_at=datetime.fromtimestamp(row["created_at"], UTC),
            duration_ms=row["duration_ms"],
            width=row["width"],
            height=row["height"],
            video_codec=row["video_codec"],
            fps=row["fps"],
            metadata=json.loads(row["media_metadata"])
            if row["media_metadata"]
            else None,
            inspection_job_id=row["inspection_job_id"],
            inspection_status=row["inspection_status"],
            inspection_error=row["inspection_error"]
            if row["inspection_error"] in ErrorCode._value2member_map_
            else None,
        )

    def get_source(self, source_id: str) -> SourceRecord:
        with self.jobs.engine.connect() as connection:
            return self._read(connection, source_id)

    def enqueue_inspection(self, source_id: str) -> Job:
        def operation(connection: Connection) -> Job:
            source = self._read(connection, source_id)
            if source.inspection_job_id and source.inspection_status in {
                "queued",
                "preflight",
                "running",
                "checkpointing",
                "waiting_memory",
            }:
                return self.jobs._get(connection, source.inspection_job_id)
            if (
                connection.execute(
                    text("SELECT COUNT(*) FROM jobs WHERE status='queued'")
                ).scalar_one()
                >= self.jobs.max_queued
            ):
                raise MediaError(ErrorCode.QUEUE_FULL)
            job_id = "job_" + uuid4().hex
            connection.execute(
                text(
                    "INSERT INTO jobs(id,project_id,type,input_json,created_at,updated_at) VALUES(:id,:project,:type,:input,:now,:now)"
                ),
                {
                    "id": job_id,
                    "project": source.project_id,
                    "type": SOURCE_INSPECTION,
                    "input": json.dumps({"source_id": source_id}),
                    "now": time.time(),
                },
            )
            connection.execute(
                text(
                    "UPDATE sources SET inspection_job_id=:job,ingest_status='inspection_pending' WHERE id=:id"
                ),
                {"job": job_id, "id": source_id},
            )
            self.jobs._event(
                connection, job_id, "job_queued", {"status": "queued", "actor": "user"}
            )
            return self.jobs._get(connection, job_id)

        return self.jobs._write(operation)

    def persist_metadata(
        self, source_id: str, job: Job, metadata: dict[str, object]
    ) -> None:
        def operation(connection: Connection) -> None:
            source = self._read(connection, source_id)
            current = self.jobs._get(connection, job.id)
            if (
                source.inspection_job_id != job.id
                or current.status != "running"
                or current.worker_id != job.worker_id
                or current.cancel_requested
                or current.lease_expires_at is None
                or current.lease_expires_at <= time.time()
            ):
                raise MediaError(ErrorCode.IMPORT_CANCELLED)
            if metadata["source_sha256"] != source.sha256:
                raise MediaError(ErrorCode.SOURCE_CHANGED)
            connection.execute(
                text(
                    "UPDATE sources SET duration_ms=:duration,width=:width,height=:height,video_codec=:codec,fps=:fps,"
                    "media_metadata=:metadata,ingest_status='inspected' WHERE id=:id"
                ),
                {
                    "id": source_id,
                    "duration": metadata["duration_ms"],
                    "width": metadata["width"],
                    "height": metadata["height"],
                    "codec": metadata["video_codec"],
                    "fps": metadata["fps"],
                    "metadata": json.dumps(metadata, allow_nan=False),
                },
            )

        self.jobs._write(operation)

    def mark_failed(self, source_id: str, job: Job) -> None:
        with self.jobs.engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE sources SET ingest_status='inspection_failed' WHERE id=:id AND inspection_job_id=:job "
                    "AND EXISTS(SELECT 1 FROM jobs WHERE id=:job AND worker_id=:worker AND lease_expires_at>:now "
                    "AND status IN ('preflight','running','checkpointing'))"
                ),
                {
                    "id": source_id,
                    "job": job.id,
                    "worker": job.worker_id,
                    "now": time.time(),
                },
            )
