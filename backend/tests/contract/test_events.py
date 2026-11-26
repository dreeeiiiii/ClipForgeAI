import asyncio
import json
from pathlib import Path

from app.adapters.events import SqliteEventStore
from app.adapters.jobs import SqliteJobStore
from app.api.events import stream_events
from app.database import create_database, migrate_database
from app.domain.jobs import JobStatus
from sqlalchemy import text


def test_persist_then_stream_and_reconnect_current_state(tmp_path: Path) -> None:
    engine = create_database(tmp_path / "events.db")
    migrate_database(engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO projects(id,name,settings,created_at,updated_at) VALUES('prj_events','test','{}',0,0)"
            )
        )
    jobs = SqliteJobStore(engine)
    job = jobs.enqueue("prj_events", "pipeline")
    events = SqliteEventStore(engine)
    saved = events.after(0)
    assert saved[0].type == "job_queued"

    async def connected() -> bool:
        return False

    async def check() -> None:
        stream = stream_events(events, None, connected, poll_seconds=0.01)
        first = await anext(stream)
        assert "event: job_snapshot" in first
        assert f"id: {saved[0].sequence}" in first
        jobs.claim("worker")
        claimed = await asyncio.wait_for(anext(stream), timeout=2)
        assert "event: job_claimed" in claimed
        cursor = int(claimed.splitlines()[0].split(": ")[1])
        await stream.aclose()
        jobs.transition(job.id, JobStatus.RUNNING, actor="worker", worker_id="worker")
        resumed = stream_events(events, cursor, connected, poll_seconds=0.01)
        snapshot = await anext(resumed)
        assert not snapshot.startswith("id:")
        data = json.loads(
            next(
                line[6:] for line in snapshot.splitlines() if line.startswith("data: ")
            )
        )
        assert data["jobs"][0]["status"] == "running"
        replay = await anext(resumed)
        assert "event: job_running" in replay
        assert (
            json.loads(
                next(
                    line[6:]
                    for line in replay.splitlines()
                    if line.startswith("data: ")
                )
            )["job_id"]
            == job.id
        )
        await resumed.aclose()

    asyncio.run(check())
    engine.dispose()
