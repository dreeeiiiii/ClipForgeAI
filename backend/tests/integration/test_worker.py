import time
from pathlib import Path
from threading import Event, Thread

import pytest
from app.adapters.jobs import SqliteJobStore
from app.database import create_database, migrate_database
from app.domain.jobs import Job, JobStatus
from sqlalchemy import text
from worker.runner import Worker, worker_lock


def seeded_store(tmp_path: Path) -> SqliteJobStore:
    engine = create_database(tmp_path / "worker.db")
    migrate_database(engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO projects(id,name,settings,created_at,updated_at) VALUES('prj_test','test','{}',0,0)"
            )
        )
    return SqliteJobStore(engine)


def test_single_worker_lock_released(tmp_path: Path) -> None:
    path = tmp_path / "worker.lock"
    with (
        worker_lock(path),
        pytest.raises(RuntimeError, match="Another"),
        worker_lock(path),
    ):
        pass
    with worker_lock(path):
        pass


def test_worker_recovers_before_claim_and_stops_with_heartbeat(tmp_path: Path) -> None:
    store = seeded_store(tmp_path)
    job = store.enqueue("prj_test", "test_handler")
    store.claim("crashed")
    with store.engine.begin() as connection:
        connection.execute(
            text("UPDATE jobs SET lease_expires_at=0,checkpoint_stage=2 WHERE id=:id"),
            {"id": job.id},
        )
    started = Event()

    def handler(current: Job, stopped: Event) -> None:
        assert current.checkpoint_stage == 2
        started.set()
        stopped.wait(5)

    worker = Worker(
        store,
        tmp_path / "worker.lock",
        handlers={"test_handler": handler},
        poll_seconds=0.02,
        lease_seconds=0.5,
        heartbeat_seconds=0.05,
    )
    thread = Thread(target=worker.run)
    thread.start()
    try:
        assert started.wait(3)
        before = store.get(job.id).lease_expires_at
        time.sleep(0.15)
        after = store.get(job.id).lease_expires_at
        assert before is not None and after is not None and after > before
        assert store.reconcile() == 0
    finally:
        worker.stop.set()
        thread.join(timeout=3)
    assert not thread.is_alive()
    assert store.get(job.id).status == JobStatus.CANCELLED
    store.engine.dispose()


def test_unknown_pipeline_never_reports_false_completion(tmp_path: Path) -> None:
    store = seeded_store(tmp_path)
    job = store.enqueue("prj_test", "pipeline")
    worker = Worker(store, tmp_path / "worker.lock")
    claimed = store.claim(worker.worker_id)
    assert claimed is not None
    worker._run_job(claimed)
    assert store.get(job.id).status == JobStatus.FAILED
    with store.engine.connect() as connection:
        assert "not implemented" in str(
            connection.execute(
                text("SELECT payload FROM job_events WHERE type='job_failed'")
            ).scalar_one()
        )
    store.engine.dispose()


def test_worker_recovers_lease_that_expires_after_startup(tmp_path: Path) -> None:
    store = seeded_store(tmp_path)
    job = store.enqueue("prj_test", "test_late_recovery")
    store.claim("crashed", ttl=0.15)
    observed = Event()

    def handler(current: Job, stopped: Event) -> None:
        assert current.worker_id != "crashed"
        observed.set()
        stopped.set()

    worker = Worker(
        store,
        tmp_path / "worker.lock",
        handlers={"test_late_recovery": handler},
        poll_seconds=0.02,
    )
    thread = Thread(target=worker.run)
    thread.start()
    try:
        assert observed.wait(3)
    finally:
        worker.stop.set()
        thread.join(timeout=3)
    assert not thread.is_alive()
    assert store.get(job.id).status == JobStatus.CANCELLED
    store.engine.dispose()


def test_worker_cleanup_is_scratch_only_at_start_and_stop(tmp_path: Path) -> None:
    from app.adapters.workspace import Workspace

    store = seeded_store(tmp_path)
    workspace = Workspace(tmp_path / "data")
    workspace.initialize()
    project = workspace.initialize_project("prj_fixture")
    source = project / "sources/source.mp4"
    source.write_bytes(b"protected fixture")
    workspace.resolve("tmp/scratch.part", write=True).write_bytes(b"scratch")
    calls: list[int] = []

    def cleanup(ttl: int) -> int:
        calls.append(ttl)
        return workspace.cleanup_tmp(ttl)

    worker = Worker(
        store, workspace.resolve("worker.lock", write=True), cleanup=cleanup
    )
    worker.stop.set()
    worker.run()
    assert calls == [60, 0]
    assert list((workspace.root / "tmp").iterdir()) == []
    assert source.read_bytes() == b"protected fixture"
    store.engine.dispose()
