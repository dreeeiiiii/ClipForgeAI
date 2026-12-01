import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from app.adapters.ffprobe import parse_metadata
from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.adapters.projects import SqliteProjectRepository
from app.adapters.uploads import DiskUploadStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.database import create_database
from app.domain.jobs import JobStatus
from app.domain.media import MediaError
from sqlalchemy import text

from backend.tests.unit.test_media_metadata import DOCUMENT


@pytest.fixture
def seeded(app_settings: Settings) -> Any:
    engine = create_database(app_settings.data_dir / "clipforge.db")
    workspace = Workspace(app_settings.data_dir)
    workspace.initialize()
    project = SqliteProjectRepository(engine).create("Metadata transactions")
    payload = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42"
    session = DiskUploadStore(engine, workspace, 1024, 0).begin(
        project.id, "fixture.mp4", ".mp4", "video/mp4"
    )
    try:
        session.write(memoryview(payload))
        source = session.finish()
    finally:
        session.close()
    jobs = SqliteJobStore(engine)
    store = SqliteSourceInspectionStore(jobs)
    metadata = parse_metadata(
        json.dumps(DOCUMENT).encode(), hashlib.sha256(payload).hexdigest()
    ).model_dump(mode="json")
    try:
        yield jobs, store, source, metadata
    finally:
        engine.dispose()


def test_competing_inspection_requests_share_one_pending_job(seeded: Any) -> None:
    jobs, store, source, _ = seeded
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(store.enqueue_inspection, source.id)
        second = pool.submit(store.enqueue_inspection, source.id)
        assert first.result().id == second.result().id
    with jobs.engine.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM jobs")).scalar_one() == 1


@pytest.mark.parametrize("violation", ["cancelled", "expired", "owner", "hash"])
def test_invalid_owner_or_source_cannot_persist_metadata(
    seeded: Any, violation: str
) -> None:
    jobs, store, source, metadata = seeded
    store.enqueue_inspection(source.id)
    job = jobs.claim("worker_" + "a" * 32)
    assert job is not None
    jobs.transition(job.id, JobStatus.RUNNING, actor="worker", worker_id=job.worker_id)
    with jobs.engine.begin() as connection:
        updates = {
            "cancelled": "cancel_requested=1",
            "expired": "lease_expires_at=0",
            "owner": "worker_id='another-worker'",
        }
        if violation in updates:
            connection.execute(
                text("UPDATE jobs SET " + updates[violation] + " WHERE id=:id"),
                {"id": job.id},
            )
    if violation == "hash":
        metadata["source_sha256"] = "b" * 64
    with pytest.raises(MediaError):
        store.persist_metadata(source.id, job, metadata)
    assert store.get_source(source.id).metadata is None
    if violation == "owner":
        store.mark_failed(source.id, job)
        assert store.get_source(source.id).ingest_status == "inspection_pending"


def test_reinspection_keeps_old_job_source_identity(seeded: Any) -> None:
    from app.adapters.imports import SqliteImportQueue

    jobs, store, source, metadata = seeded
    first = store.enqueue_inspection(source.id)
    job = jobs.claim("worker_" + "a" * 32)
    assert job is not None
    jobs.transition(job.id, JobStatus.RUNNING, actor="worker", worker_id=job.worker_id)
    store.persist_metadata(source.id, job, metadata)
    jobs.transition(
        job.id, JobStatus.CHECKPOINTING, actor="worker", worker_id=job.worker_id
    )
    jobs.transition(
        job.id, JobStatus.COMPLETED, actor="worker", worker_id=job.worker_id
    )
    second = store.enqueue_inspection(source.id)
    assert second.id != first.id
    assert SqliteImportQueue(jobs).import_status(first.id)["source_id"] == source.id
