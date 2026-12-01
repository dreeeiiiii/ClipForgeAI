import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from app.adapters.jobs import SqliteJobStore
from app.adapters.projects import SqliteProjectRepository
from app.adapters.workspace import Workspace
from app.config import REPOSITORY_ROOT, Settings
from app.database import create_database
from app.domain.imports import IMPORT_NOTICE_VERSION, YOUTUBE_IMPORT
from app.domain.jobs import JobStatus
from app.domain.source_urls import SourceUrlError
from app.domain.uploads import UploadError
from app.main import create_app
from app.modules.ingest.models import YoutubeJobInput
from app.modules.ingest.source_urls import SourceUrlClient
from fastapi.testclient import TestClient
from sqlalchemy import text
from worker.runner import Worker
from worker.youtube_child import YoutubeChildRequest, acquire
from worker.youtube_import import YoutubeImportHandler

from backend.tests.integration.test_youtube_adapter import (
    MP4,
    VIDEO,
    FixtureTransport,
    Resolver,
)


def payload() -> dict[str, object]:
    return {
        "url": f"https://www.youtube.com/watch?v={VIDEO}",
        "authorized": True,
        "notice_version": IMPORT_NOTICE_VERSION,
        "authorized_at": time.time(),
    }


def claim(app_settings: Settings) -> tuple[SqliteJobStore, Any, Any]:
    Workspace(app_settings.data_dir).initialize()
    engine = create_database(app_settings.data_dir / "clipforge.db")
    projects = SqliteProjectRepository(engine)
    project = projects.create("YouTube fixture")
    store = SqliteJobStore(engine)
    job = store.enqueue(project.id, YOUTUBE_IMPORT, payload=payload())
    job = store.claim("worker_" + "a" * 32)
    assert job is not None
    job = store.transition(
        job.id, JobStatus.RUNNING, actor="worker", worker_id=job.worker_id
    )
    return store, project, job


def test_api_worker_real_child_yt_dlp_publication_and_purge(
    app_settings: Settings, monkeypatch: Any
) -> None:
    settings = app_settings.model_copy(update={"disk_floor_bytes": 0})
    real_popen = subprocess.Popen
    calls = []

    def controlled_child(argv: list[str], **kwargs: Any) -> Any:
        assert argv == [sys.executable, "-m", "worker.youtube_child"]
        assert kwargs["cwd"] == REPOSITORY_ROOT / "backend"
        import os

        assert kwargs["env"].get(
            "SystemDrive", kwargs["env"].get("SYSTEMDRIVE")
        ) == os.environ.get("SystemDrive")
        assert not {"HTTP_PROXY", "HTTPS_PROXY", "PYTHONPATH"} & {
            key.upper() for key in kwargs["env"]
        }
        calls.append(argv)
        driver = Path(__file__).parents[1] / "fixtures/youtube_child_driver.py"
        return real_popen([sys.executable, str(driver)], **kwargs)

    monkeypatch.setattr("worker.youtube_import.subprocess.Popen", controlled_child)
    with TestClient(
        create_app(settings),
        base_url="http://127.0.0.1:8000",
        headers={"X-Requested-With": "clipforge"},
    ) as client:
        pid = client.post("/api/v1/projects", json={"name": "API to child"}).json()[
            "id"
        ]
        response = client.post(
            f"/api/v1/projects/{pid}/sources",
            json={
                "kind": "youtube",
                "url": f"https://youtu.be/{VIDEO}",
                "authorized": True,
                "notice_version": IMPORT_NOTICE_VERSION,
            },
        )
        assert response.status_code == 202
        job_id = response.json()["job_id"]
        store = SqliteJobStore(client.app.state.services.database)
        worker = Worker(
            store,
            settings.data_dir / "test.lock",
            handlers={YOUTUBE_IMPORT: YoutubeImportHandler(store, settings)},
        )
        job = store.claim(worker.worker_id)
        assert job is not None
        worker._run_job(job)
        result = client.get(f"/api/v1/jobs/{job_id}").json()
        assert result["status"] == "completed", result
        assert calls and result["source_id"]
        with store.engine.connect() as connection:
            row = (
                connection.execute(
                    text("SELECT * FROM sources WHERE job_id=:id"), {"id": job_id}
                )
                .mappings()
                .one()
            )
            assert row["kind"] == "youtube" and row["ingest_status"] == "downloaded"
            assert row["original_ref"] == f"https://www.youtube.com/watch?v={VIDEO}"
        source = settings.data_dir / row["path"]
        assert source.read_bytes() == MP4
        assert not list((settings.data_dir / "tmp").iterdir())
        assert client.delete(f"/api/v1/projects/{pid}").status_code == 204
        assert (
            client.delete(
                f"/api/v1/projects/{pid}", params={"purge": True, "confirmation": pid}
            ).status_code
            == 204
        )
        assert source.read_bytes() == MP4


def test_published_source_reused_after_interrupted_completion(
    app_settings: Settings,
) -> None:
    settings = app_settings.model_copy(update={"disk_floor_bytes": 0})
    store, project, job = claim(settings)
    request = YoutubeChildRequest(
        settings=settings,
        project_id=project.id,
        job_id=job.id,
        worker_id=job.worker_id,
        request=YoutubeJobInput.model_validate(payload()),
    )
    transport = FixtureTransport()
    client = SourceUrlClient(Resolver(), transport, 4194304, auxiliary=True)
    try:
        source = acquire(request, client)
        count = len(transport.calls)
        assert acquire(request, client) == source
        assert len(transport.calls) == count
        with store.engine.connect() as connection:
            assert (
                connection.execute(text("SELECT COUNT(*) FROM sources")).scalar_one()
                == 1
            )
    finally:
        store.engine.dispose()


def test_failed_source_integrity_check_never_reports_completion(
    app_settings: Settings, monkeypatch: Any
) -> None:
    settings = app_settings.model_copy(update={"disk_floor_bytes": 0})
    store, project, job = claim(settings)
    request = YoutubeChildRequest(
        settings=settings,
        project_id=project.id,
        job_id=job.id,
        worker_id=job.worker_id,
        request=YoutubeJobInput.model_validate(payload()),
    )
    acquire(
        request,
        SourceUrlClient(Resolver(), FixtureTransport(), 4194304, auxiliary=True),
    )
    with store.engine.begin() as connection:
        connection.execute(
            text("UPDATE sources SET sha256='corrupt-metadata' WHERE job_id=:id"),
            {"id": job.id},
        )
    store.transition(job.id, JobStatus.FAILED, actor="worker", worker_id=job.worker_id)
    store.transition(job.id, JobStatus.QUEUED, actor="user")
    real_popen = subprocess.Popen

    def controlled_child(argv: list[str], **kwargs: Any) -> Any:
        driver = Path(__file__).parents[1] / "fixtures/youtube_child_driver.py"
        return real_popen([sys.executable, str(driver)], **kwargs)

    monkeypatch.setattr("worker.youtube_import.subprocess.Popen", controlled_child)
    worker = Worker(
        store,
        settings.data_dir / "retry.lock",
        handlers={YOUTUBE_IMPORT: YoutubeImportHandler(store, settings)},
    )
    retry = store.claim(worker.worker_id)
    assert retry is not None
    try:
        worker._run_job(retry)
        assert store.get(job.id).status == JobStatus.FAILED
        with store.engine.connect() as connection:
            assert (
                connection.execute(text("SELECT COUNT(*) FROM sources")).scalar_one()
                == 1
            )
    finally:
        store.engine.dispose()


@pytest.mark.parametrize("state", ["cancelled", "expired"])
def test_no_network_or_publication_without_active_owner(
    app_settings: Settings, state: str
) -> None:
    store, project, job = claim(app_settings)
    with store.engine.begin() as connection:
        if state == "expired":
            connection.execute(
                text("UPDATE jobs SET lease_expires_at=0 WHERE id=:id"), {"id": job.id}
            )
        else:
            connection.execute(
                text("UPDATE jobs SET cancel_requested=1 WHERE id=:id"), {"id": job.id}
            )
    transport = FixtureTransport()
    request = YoutubeChildRequest(
        settings=app_settings,
        project_id=project.id,
        job_id=job.id,
        worker_id=job.worker_id,
        request=YoutubeJobInput.model_validate(payload()),
    )
    try:
        with pytest.raises(SourceUrlError) as refused:
            acquire(
                request, SourceUrlClient(Resolver(), transport, 4194304, auxiliary=True)
            )
        assert refused.value.code == "IMPORT_CANCELLED" and not transport.calls
    finally:
        store.engine.dispose()


def test_cancellation_during_acquisition_cleans_scratch_and_never_publishes(
    app_settings: Settings,
) -> None:
    from app.adapters.youtube import YoutubeFormat

    settings = app_settings.model_copy(update={"disk_floor_bytes": 0})
    store, project, job = claim(settings)
    transport = FixtureTransport()
    original_open = transport.open

    def cancelled(*args: Any, **kwargs: Any) -> Any:
        with store.engine.begin() as connection:
            connection.execute(
                text("UPDATE jobs SET cancel_requested=1 WHERE id=:id"), {"id": job.id}
            )
        return original_open(*args, **kwargs)

    transport.open = cancelled
    request = YoutubeChildRequest(
        settings=settings,
        project_id=project.id,
        job_id=job.id,
        worker_id=job.worker_id,
        request=YoutubeJobInput.model_validate(payload()),
    )
    from backend.tests.integration.test_youtube_adapter import MEDIA

    try:
        with pytest.raises(UploadError) as refused:
            acquire(
                request,
                SourceUrlClient(Resolver(), transport, 4194304, auxiliary=True),
                extractor=lambda *_: YoutubeFormat(
                    url=MEDIA, ext="mp4", vcodec="avc1", acodec="mp4a"
                ),
            )
        assert str(refused.value) == "IMPORT_CANCELLED"
        assert not list((settings.data_dir / "tmp").iterdir())
        with store.engine.connect() as connection:
            assert (
                connection.execute(text("SELECT COUNT(*) FROM sources")).scalar_one()
                == 0
            )
    finally:
        store.engine.dispose()


def test_production_child_rejects_malformed_input_without_network() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "worker.youtube_child"],
        cwd=REPOSITORY_ROOT / "backend",
        input=b"{}",
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert result.returncode != 0 and not result.stdout


def test_parent_terminates_cancelled_child_and_cleans_only_its_scratch(
    app_settings: Settings, monkeypatch: Any
) -> None:
    from threading import Thread

    from app.adapters.imports import SqliteImportQueue

    Workspace(app_settings.data_dir).initialize()
    store = SqliteJobStore(create_database(app_settings.data_dir / "clipforge.db"))
    project = SqliteProjectRepository(store.engine).create("cancel child")
    store.enqueue(project.id, YOUTUBE_IMPORT, payload=payload())
    handler = YoutubeImportHandler(store, app_settings)
    worker = Worker(
        store, app_settings.data_dir / "test.lock", handlers={YOUTUBE_IMPORT: handler}
    )
    job = store.claim(worker.worker_id)
    assert job is not None
    scratch = app_settings.data_dir / "tmp" / ("upload_" + job.id[4:] + ".part")
    unrelated = app_settings.data_dir / "tmp" / "other.part"
    unrelated.write_bytes(b"preserve unrelated")
    real_popen = subprocess.Popen
    children = []

    def waiting_child(argv: list[str], **kwargs: Any) -> Any:
        driver = Path(__file__).parents[1] / "fixtures/youtube_waiting_child.py"
        child = real_popen([sys.executable, str(driver)], **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr("worker.youtube_import.subprocess.Popen", waiting_child)

    def cancel() -> None:
        deadline = time.monotonic() + 5
        while not scratch.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        SqliteImportQueue(store).cancel_import(job.id)

    thread = Thread(target=cancel)
    thread.start()
    try:
        worker._run_job(job)
        thread.join(timeout=6)
        assert not thread.is_alive() and not scratch.exists()
        assert unrelated.read_bytes() == b"preserve unrelated"
        assert store.get(job.id).status == JobStatus.CANCELLED
        assert children and children[0].poll() is not None
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
        store.engine.dispose()
