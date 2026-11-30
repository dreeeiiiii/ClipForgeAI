import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from app.adapters.jobs import SqliteJobStore
from app.adapters.projects import SqliteProjectRepository
from app.adapters.workspace import Workspace
from app.database import create_database, migrate_database
from app.domain.jobs import JobStatus
from app.domain.projects import ProjectConflict, ProjectNotFound
from sqlalchemy import text


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteProjectRepository]:
    engine = create_database(tmp_path / "projects.db")
    migrate_database(engine)
    try:
        yield SqliteProjectRepository(engine)
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "status", ["queued", "preflight", "running", "checkpointing", "waiting_memory"]
)
def test_pending_jobs_block_deletion(
    repository: SqliteProjectRepository, status: str
) -> None:
    project = repository.create("Busy")
    job = SqliteJobStore(repository.engine).enqueue(project.id, "pipeline")
    with repository.engine.begin() as connection:
        connection.execute(
            text("UPDATE jobs SET status=:status WHERE id=:id"),
            {"status": status, "id": job.id},
        )
    with pytest.raises(ProjectConflict):
        repository.delete(project.id, purge=False)
    assert repository.get(project.id).deleted_at is None


def test_confirmed_metadata_purge_preserves_media_and_removes_dependencies(
    repository: SqliteProjectRepository, tmp_path: Path
) -> None:
    project = repository.create("Preserve sources")
    workspace = Workspace(tmp_path)
    workspace.initialize()
    root = workspace.initialize_project(project.id)
    source = root / "sources" / "original.mp4"
    source.write_bytes(b"owner source fixture")
    jobs = SqliteJobStore(repository.engine)
    job = jobs.enqueue(project.id, "pipeline")
    with repository.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE jobs SET status='completed',lease_expires_at=:future WHERE id=:id"
            ),
            {"future": time.time() + 60, "id": job.id},
        )
    with pytest.raises(ProjectConflict):
        repository.delete(project.id, purge=False)
    with repository.engine.begin() as connection:
        connection.execute(
            text("UPDATE jobs SET lease_expires_at=NULL WHERE id=:id"), {"id": job.id}
        )
        connection.execute(
            text(
                "INSERT INTO artifacts(id,job_id,stage,kind,path,sha256,size_bytes,schema_version,created_at) VALUES('art_test',:job,'inspect','source_meta','projects/meta.json','hash',0,'1',0)"
            ),
            {"job": job.id},
        )
    other = repository.create("Keep")
    with pytest.raises(ProjectConflict):
        repository.delete(project.id, purge=True)
    repository.delete(project.id, purge=False)
    deleted = repository.get(project.id, include_deleted=True)
    repository.delete(project.id, purge=False)
    assert repository.get(project.id, include_deleted=True) == deleted
    with pytest.raises(ProjectNotFound):
        jobs.enqueue(project.id, "pipeline")
    repository.delete(project.id, purge=True)
    with pytest.raises(ProjectNotFound):
        repository.get(project.id, include_deleted=True)
    assert repository.get(other.id).name == "Keep"
    with repository.engine.connect() as connection:
        for table in ("jobs", "job_events", "artifacts"):
            assert (
                connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
                == 0
            )
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
    assert source.read_bytes() == b"owner source fixture"


def test_enqueue_and_delete_are_serialized(repository: SqliteProjectRepository) -> None:
    project = repository.create("Concurrent")
    jobs = SqliteJobStore(repository.engine)

    def enqueue() -> bool:
        try:
            jobs.enqueue(project.id, "pipeline")
            return True
        except ProjectNotFound:
            return False

    def delete() -> bool:
        try:
            repository.delete(project.id, purge=False)
            return True
        except ProjectConflict:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        queued = pool.submit(enqueue)
        deleted = pool.submit(delete)
        assert queued.result() != deleted.result()


def test_retry_cannot_requeue_deleted_project(
    repository: SqliteProjectRepository,
) -> None:
    project = repository.create("Failed")
    jobs = SqliteJobStore(repository.engine)
    job = jobs.enqueue(project.id, "pipeline")
    with repository.engine.begin() as connection:
        connection.execute(
            text("UPDATE jobs SET status='failed' WHERE id=:id"), {"id": job.id}
        )
    repository.delete(project.id, purge=False)
    with pytest.raises(ProjectNotFound):
        jobs.transition(job.id, JobStatus.QUEUED, actor="user")
    assert jobs.get(job.id).status == JobStatus.FAILED
