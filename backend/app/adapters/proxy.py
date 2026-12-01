import json
import time
from uuid import uuid4

from sqlalchemy import Connection, text

from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.domain.errors.codes import ErrorCode
from app.domain.jobs import Job, JobStatus, validate_transition
from app.domain.media import MediaError, SourceRecord
from app.domain.proxy import PROXY_GENERATION, proxy_profile
from app.modules.ingest.proxy import proxy_input
from app.modules.ingest.proxy_models import ProxyArtifact
from app.ports.proxy import ProxyStore


class SqliteProxyStore(ProxyStore):
    def __init__(self, jobs: SqliteJobStore, preview_height: int) -> None:
        self.jobs, self.preview_height = jobs, preview_height

    def enqueue(self, source_id: str) -> Job:
        def operation(connection: Connection) -> Job:
            source = SqliteSourceInspectionStore._read(connection, source_id)
            proxy_input(source, self.preview_height)
            pending = connection.execute(
                text(
                    "SELECT id FROM jobs WHERE type=:type AND json_extract(input_json,'$.source_id')=:source "
                    "AND status IN ('queued','preflight','running','checkpointing','waiting_memory')"
                ),
                {"type": PROXY_GENERATION, "source": source_id},
            ).scalar()
            if pending:
                return self.jobs._get(connection, pending)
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
                    "INSERT INTO jobs(id,project_id,type,input_json,created_at,updated_at) "
                    "VALUES(:id,:project,:type,:input,:now,:now)"
                ),
                {
                    "id": job_id,
                    "project": source.project_id,
                    "type": PROXY_GENERATION,
                    "input": json.dumps({"source_id": source_id}),
                    "now": time.time(),
                },
            )
            self.jobs._event(
                connection, job_id, "job_queued", {"status": "queued", "actor": "user"}
            )
            return self.jobs._get(connection, job_id)

        return self.jobs._write(operation)

    def cached(self, source: SourceRecord, cache_key: str) -> ProxyArtifact | None:
        with self.jobs.engine.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT a.* FROM artifacts a JOIN jobs j ON j.id=a.job_id "
                        "WHERE j.project_id=:project AND a.kind='preview' AND a.cache_key=:key "
                        "AND CASE WHEN json_valid(a.metadata_json) THEN json_extract(a.metadata_json,'$.source_id') END=:source "
                        "ORDER BY a.created_at DESC LIMIT 1"
                    ),
                    {
                        "project": source.project_id,
                        "key": cache_key,
                        "source": source.id,
                    },
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        try:
            artifact = ProxyArtifact.model_validate_json(row["metadata_json"])
            if (
                artifact.source_sha256 != source.sha256
                or artifact.cache_key != cache_key
                or artifact.profile != proxy_profile(self.preview_height)
                or any(
                    row[field] != getattr(artifact, field)
                    for field in (
                        "id",
                        "job_id",
                        "path",
                        "sha256",
                        "size_bytes",
                        "cache_key",
                    )
                )
            ):
                return None
            return artifact
        except ValueError:
            return None

    def result(self, source_id: str) -> ProxyArtifact:
        source = SqliteSourceInspectionStore(self.jobs).get_source(source_id)
        _, key = proxy_input(source, self.preview_height)
        artifact = self.cached(source, key)
        if artifact is None:
            raise MediaError(ErrorCode.PROXY_ARTIFACT_NOT_FOUND)
        return artifact

    def publish(self, job: Job, artifact: ProxyArtifact) -> None:
        def operation(connection: Connection) -> None:
            source = SqliteSourceInspectionStore._read(connection, artifact.source_id)
            current = self.jobs._get(connection, job.id)
            if (
                current.status != "running"
                or current.worker_id != job.worker_id
                or current.cancel_requested
                or current.lease_expires_at is None
                or current.lease_expires_at <= time.time()
                or source.project_id != job.project_id
                or current.project_id != source.project_id
                or current.input.get("source_id") != source.id
            ):
                raise MediaError(ErrorCode.IMPORT_CANCELLED)
            _, key = proxy_input(source, self.preview_height)
            if artifact.source_sha256 != source.sha256 or artifact.cache_key != key:
                raise MediaError(ErrorCode.SOURCE_CHANGED)
            validate_transition(current.status, JobStatus.CHECKPOINTING)
            if artifact.job_id != job.id:
                registered = connection.execute(
                    text(
                        "SELECT a.metadata_json FROM artifacts a JOIN jobs j ON j.id=a.job_id "
                        "WHERE a.id=:id AND a.job_id=:job AND j.project_id=:project AND a.cache_key=:key"
                    ),
                    {
                        "id": artifact.id,
                        "job": artifact.job_id,
                        "project": source.project_id,
                        "key": key,
                    },
                ).scalar()
                if registered != artifact.model_dump_json():
                    raise MediaError(ErrorCode.PROXY_GENERATION_FAILED)
            if artifact.job_id == job.id:
                connection.execute(
                    text(
                        "INSERT INTO artifacts(id,job_id,stage,kind,path,sha256,size_bytes,schema_version,created_at,cache_key,metadata_json) "
                        "VALUES(:id,:job,'generate_proxy','preview',:path,:sha,:size,'1',:now,:key,:metadata)"
                    ),
                    {
                        "id": artifact.id,
                        "job": job.id,
                        "path": artifact.path,
                        "sha": artifact.sha256,
                        "size": artifact.size_bytes,
                        "now": time.time(),
                        "key": key,
                        "metadata": artifact.model_dump_json(),
                    },
                )
            self.jobs._event(
                connection,
                job.id,
                "proxy_ready",
                {
                    "artifact": artifact.model_dump(mode="json"),
                    "cache_hit": artifact.job_id != job.id,
                },
            )
            connection.execute(
                text(
                    "UPDATE jobs SET status='checkpointing',checkpoint_stage=2,updated_at=:now WHERE id=:id"
                ),
                {"id": job.id, "now": time.time()},
            )
            self.jobs._event(
                connection,
                job.id,
                "job_checkpointing",
                {"from": "running", "status": "checkpointing", "actor": "worker"},
            )

        self.jobs._write(operation)
