"""Short SQLite transactions; all state changes validate and persist an event atomically."""

import json
import time
from collections.abc import Callable
from typing import TypeVar
from uuid import uuid4

from sqlalchemy import Connection, Engine, RowMapping, text
from sqlalchemy.exc import OperationalError

from app.domain.jobs import ACTIVE, Job, JobStatus, validate_transition
from app.domain.projects import ProjectNotFound

T = TypeVar("T")


def job_from_row(row: RowMapping) -> Job:
    lease = row["lease_expires_at"]
    return Job(
        id=str(row["id"]),
        project_id=str(row["project_id"]),
        type=str(row["type"]),
        status=JobStatus(str(row["status"])),
        checkpoint_stage=int(str(row["checkpoint_stage"])),
        worker_id=str(row["worker_id"]) if row["worker_id"] is not None else None,
        lease_expires_at=float(str(lease)) if lease is not None else None,
        cancel_requested=bool(row["cancel_requested"]),
        input=json.loads(str(row["input_json"])),
    )


class SqliteJobStore:
    def __init__(self, engine: Engine, max_queued: int = 5) -> None:
        self.engine = engine
        self.max_queued = max_queued

    def _write(self, operation: Callable[[Connection], T]) -> T:
        for attempt in range(3):
            try:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql("BEGIN IMMEDIATE")
                    return operation(connection)
            except OperationalError as error:
                if "locked" not in str(error).lower() or attempt == 2:
                    raise
                time.sleep(0.05 * 2**attempt)
        raise RuntimeError("Unreachable retry state")

    @staticmethod
    def _event(
        connection: Connection, job_id: str, event_type: str, payload: dict[str, object]
    ) -> None:
        connection.execute(
            text(
                "INSERT INTO job_events(id,job_id,type,payload,created_at) VALUES(:id,:job,:type,:payload,:at)"
            ),
            {
                "id": "evt_" + uuid4().hex,
                "job": job_id,
                "type": event_type,
                "payload": json.dumps(payload),
                "at": time.time(),
            },
        )

    def enqueue(
        self,
        project_id: str,
        job_type: str,
        *,
        priority: int = 0,
        payload: dict[str, object] | None = None,
    ) -> Job:
        job_id = "job_" + uuid4().hex
        now = time.time()

        def operation(connection: Connection) -> Job:
            project = connection.execute(
                text("SELECT id FROM projects WHERE id=:id AND deleted_at IS NULL"),
                {"id": project_id},
            ).first()
            if project is None:
                raise ProjectNotFound(project_id)
            queued = connection.execute(
                text("SELECT COUNT(*) FROM jobs WHERE status='queued'")
            ).scalar_one()
            if queued >= self.max_queued:
                raise ValueError("QUEUE_FULL: wait for a queued job to finish")
            connection.execute(
                text(
                    "INSERT INTO jobs(id,project_id,type,priority,created_at,updated_at,input_json) VALUES(:id,:project,:type,:priority,:now,:now,:input)"
                ),
                {
                    "id": job_id,
                    "project": project_id,
                    "type": job_type,
                    "priority": priority,
                    "now": now,
                    "input": json.dumps(payload or {}),
                },
            )
            self._event(
                connection, job_id, "job_queued", {"status": "queued", "actor": "user"}
            )
            return self._get(connection, job_id)

        return self._write(operation)

    @staticmethod
    def _get(connection: Connection, job_id: str) -> Job:
        row = (
            connection.execute(text("SELECT * FROM jobs WHERE id=:id"), {"id": job_id})
            .mappings()
            .one()
        )
        return job_from_row(row)

    def get(self, job_id: str) -> Job:
        with self.engine.connect() as connection:
            return self._get(connection, job_id)

    def claim(self, worker_id: str, *, ttl: float = 30) -> Job | None:
        if ttl <= 0:
            raise ValueError("Lease TTL must be positive")
        validate_transition(JobStatus.QUEUED, JobStatus.PREFLIGHT)

        def operation(connection: Connection) -> Job | None:
            # Even two accidental workers cannot obtain simultaneous active jobs.
            active = connection.execute(
                text(
                    "SELECT COUNT(*) FROM jobs WHERE status IN ('preflight','running','checkpointing','waiting_memory')"
                )
            ).scalar_one()
            if active:
                return None
            row = (
                connection.execute(
                    text(
                        "UPDATE jobs SET status='preflight',worker_id=:worker,lease_expires_at=:expiry,updated_at=:now,attempts=attempts+1 WHERE id=(SELECT id FROM jobs WHERE status='queued' ORDER BY priority DESC,created_at,id LIMIT 1) AND status='queued' RETURNING *"
                    ),
                    {
                        "worker": worker_id,
                        "expiry": time.time() + ttl,
                        "now": time.time(),
                    },
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            job = job_from_row(row)
            self._event(
                connection,
                job.id,
                "job_claimed",
                {"status": "preflight", "actor": "worker", "worker_id": worker_id},
            )
            return job

        return self._write(operation)

    def transition(
        self,
        job_id: str,
        target: JobStatus,
        *,
        actor: str,
        worker_id: str | None = None,
        reason: str = "",
    ) -> Job:
        def operation(connection: Connection) -> Job:
            job = self._get(connection, job_id)
            validate_transition(job.status, target)
            if (
                target == JobStatus.QUEUED
                and connection.execute(
                    text("SELECT id FROM projects WHERE id=:id AND deleted_at IS NULL"),
                    {"id": job.project_id},
                ).first()
                is None
            ):
                raise ProjectNotFound(job.project_id)
            if job.status in ACTIVE and (
                worker_id != job.worker_id
                or job.lease_expires_at is None
                or job.lease_expires_at <= time.time()
            ):
                raise ValueError(
                    "Worker lease is absent, expired, or owned by another worker"
                )
            terminal = target in {
                JobStatus.FAILED,
                JobStatus.COMPLETED,
                JobStatus.CANCELLED,
                JobStatus.QUEUED,
            }
            connection.execute(
                text(
                    "UPDATE jobs SET status=:status,updated_at=:at,worker_id=:worker,lease_expires_at=:lease WHERE id=:id"
                ),
                {
                    "status": target.value,
                    "at": time.time(),
                    "id": job_id,
                    "worker": None if terminal else job.worker_id,
                    "lease": None if terminal else job.lease_expires_at,
                },
            )
            self._event(
                connection,
                job_id,
                "job_" + target.value,
                {
                    "from": job.status.value,
                    "status": target.value,
                    "actor": actor,
                    "reason": reason,
                },
            )
            return self._get(connection, job_id)

        return self._write(operation)

    def heartbeat(self, job_id: str, worker_id: str, *, ttl: float = 30) -> bool:
        if ttl <= 0:
            raise ValueError("Lease TTL must be positive")

        def operation(connection: Connection) -> bool:
            result = connection.execute(
                text(
                    "UPDATE jobs SET lease_expires_at=:expiry,updated_at=:now WHERE id=:id AND worker_id=:worker AND lease_expires_at>:now AND status IN ('preflight','running','checkpointing','waiting_memory')"
                ),
                {
                    "expiry": time.time() + ttl,
                    "now": time.time(),
                    "id": job_id,
                    "worker": worker_id,
                },
            )
            return result.rowcount == 1

        return self._write(operation)

    def reconcile(self) -> int:
        def operation(connection: Connection) -> int:
            rows = (
                connection.execute(
                    text(
                        "SELECT * FROM jobs WHERE status IN ('preflight','running','checkpointing','waiting_memory') AND (lease_expires_at IS NULL OR lease_expires_at <= :now)"
                    ),
                    {"now": time.time()},
                )
                .mappings()
                .all()
            )
            for row in rows:
                job = job_from_row(row)
                validate_transition(job.status, JobStatus.QUEUED, recovering=True)
                connection.execute(
                    text(
                        "UPDATE jobs SET status='queued',worker_id=NULL,lease_expires_at=NULL,stage_index=checkpoint_stage+1,updated_at=:now WHERE id=:id"
                    ),
                    {"now": time.time(), "id": job.id},
                )
                self._event(
                    connection,
                    job.id,
                    "orphan_recovered",
                    {
                        "actor": "system",
                        "status": "queued",
                        "checkpoint_stage": job.checkpoint_stage,
                    },
                )
            return len(rows)

        return self._write(operation)
