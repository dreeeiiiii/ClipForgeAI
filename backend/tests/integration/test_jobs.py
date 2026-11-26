import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from app.adapters.jobs import SqliteJobStore
from app.database import create_database, migrate_database
from app.domain.jobs import InvalidTransition, JobStatus
from sqlalchemy import text


@pytest.fixture
def store(tmp_path: Path) -> SqliteJobStore:
    engine = create_database(tmp_path / "jobs.db")
    migrate_database(engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO projects(id,name,settings,created_at,updated_at) VALUES('prj_test','Test','{}',0,0)"
            )
        )
    return SqliteJobStore(engine)


def test_concurrent_claim_only_grants_one_global_job(store: SqliteJobStore) -> None:
    first = store.enqueue("prj_test", "pipeline", priority=1)
    preferred = store.enqueue("prj_test", "pipeline", priority=10)
    with ThreadPoolExecutor(max_workers=8) as pool:
        claimed = list(pool.map(lambda i: store.claim(f"worker_{i}"), range(12)))
    winners = [job for job in claimed if job is not None]
    assert len(winners) == 1
    assert winners[0].id == preferred.id
    assert store.get(first.id).status == JobStatus.QUEUED
    with store.engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM job_events WHERE type='job_claimed'")
            ).scalar_one()
            == 1
        )


def test_illegal_transition_and_lease_owner_rejected_atomically(
    store: SqliteJobStore,
) -> None:
    queued = store.enqueue("prj_test", "pipeline")
    with pytest.raises(InvalidTransition):
        store.transition(queued.id, JobStatus.COMPLETED, actor="user")
    job = store.claim("worker")
    assert job is not None
    with pytest.raises(ValueError, match="lease"):
        store.transition(job.id, JobStatus.RUNNING, actor="worker", worker_id="other")
    assert store.heartbeat(job.id, "other") is False
    assert store.heartbeat(job.id, "worker") is True
    store.transition(job.id, JobStatus.RUNNING, actor="worker", worker_id="worker")
    store.transition(
        job.id, JobStatus.CHECKPOINTING, actor="worker", worker_id="worker"
    )
    store.transition(job.id, JobStatus.COMPLETED, actor="worker", worker_id="worker")
    assert store.heartbeat(job.id, "worker") is False
    with store.engine.connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM job_events")).scalar_one()
            == 5
        )


def test_expired_lease_recovers_checkpoint_and_blocks_old_worker(
    store: SqliteJobStore,
) -> None:
    queued = store.enqueue("prj_test", "pipeline")
    store.claim("old")
    with store.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE jobs SET lease_expires_at=:expiry,checkpoint_stage=3 WHERE id=:id"
            ),
            {"expiry": time.time() - 1, "id": queued.id},
        )
    assert store.heartbeat(queued.id, "old") is False
    assert store.reconcile() == 1
    assert store.reconcile() == 0
    recovered = store.claim("new")
    assert recovered is not None and recovered.checkpoint_stage == 3
    assert recovered.worker_id == "new"


def test_queue_limit_and_migration_refuses_active_worker(store: SqliteJobStore) -> None:
    store.max_queued = 1
    store.enqueue("prj_test", "pipeline")
    with pytest.raises(ValueError, match="QUEUE_FULL"):
        store.enqueue("prj_test", "pipeline")
    store.claim("worker")
    with pytest.raises(RuntimeError, match="active lease"):
        migrate_database(store.engine)
