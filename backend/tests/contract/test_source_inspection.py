import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from app.adapters.ffprobe import FfprobeInspector
from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.domain.media import SOURCE_INSPECTION
from app.main import create_app
from fastapi.testclient import TestClient
from worker.runner import Worker
from worker.source_inspection import SourceInspectionHandler

from backend.tests.fixtures.media import generate_video


@pytest.fixture
def client(app_settings: Settings) -> Iterator[TestClient]:
    settings = app_settings.model_copy(update={"disk_floor_bytes": 0})
    with TestClient(
        create_app(settings),
        base_url="http://127.0.0.1:8000",
        headers={"X-Requested-With": "clipforge"},
    ) as session:
        yield session


def upload(client: TestClient, body: bytes) -> dict[str, Any]:
    project = client.post("/api/v1/projects", json={"name": "Inspection"}).json()["id"]
    response = client.post(
        f"/api/v1/projects/{project}/sources?filename=video.mp4",
        content=body,
        headers={"Content-Type": "video/mp4"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def process(client: TestClient, settings: Settings) -> str:
    jobs = SqliteJobStore(client.app.state.services.database)
    worker = Worker(
        jobs,
        settings.data_dir / "test.lock",
        handlers={
            SOURCE_INSPECTION: SourceInspectionHandler(
                jobs,
                SqliteSourceInspectionStore(jobs),
                FfprobeInspector(Workspace(settings.data_dir), 15, 1),
            )
        },
    )
    job = jobs.claim(worker.worker_id)
    assert job is not None
    worker._run_job(job)
    return job.id


def test_upload_queue_real_probe_metadata_restart_and_purge(
    client: TestClient, app_settings: Settings, tmp_path: Path
) -> None:
    original = generate_video(tmp_path).read_bytes()
    receipt = upload(client, original)
    path = "/api/v1/sources/" + receipt["id"]
    assert client.get(path).json()["metadata"] is None
    first = client.post(path + "/inspect")
    assert first.status_code == 202
    assert client.post(path + "/inspect").json()["job_id"] == first.json()["job_id"]
    assert client.delete("/api/v1/projects/" + receipt["project_id"]).status_code == 409
    job_id = process(client, app_settings)
    assert client.get("/api/v1/jobs/" + job_id).json()["status"] == "completed"
    source = client.get(path).json()
    assert (
        source["inspection_status"] == "completed"
        and source["ingest_status"] == "inspected"
    )
    assert (
        source["width"] == 64
        and source["height"] == 48
        and source["video_codec"] == "h264"
    )
    assert source["fps"] == pytest.approx(30000 / 1001)
    assert source["metadata"]["audio"][0]["channel_layout"] == "stereo"
    assert source["metadata"]["source_sha256"] == hashlib.sha256(original).hexdigest()
    assert source["metadata"]["probe_version"]
    with TestClient(
        create_app(app_settings), base_url="http://127.0.0.1:8000"
    ) as restarted:
        assert restarted.get(path).json()["metadata"] == source["metadata"]
    source_file = app_settings.data_dir / receipt["path"]
    assert source_file.read_bytes() == original
    project = "/api/v1/projects/" + receipt["project_id"]
    assert client.delete(project).status_code == 204
    assert client.get(path).status_code == 404
    assert client.post(path + "/inspect").status_code == 404
    assert (
        client.delete(
            project, params={"purge": True, "confirmation": receipt["project_id"]}
        ).status_code
        == 204
    )
    assert source_file.read_bytes() == original
    with client.app.state.services.database.connect() as connection:
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()


def test_invalid_media_fails_without_fabricated_metadata(
    client: TestClient, app_settings: Settings
) -> None:
    invalid = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42broken"
    receipt = upload(client, invalid)
    path = "/api/v1/sources/" + receipt["id"]
    client.post(path + "/inspect")
    process(client, app_settings)
    source = client.get(path).json()
    assert source["metadata"] is None and source["duration_ms"] is None
    assert (
        source["inspection_status"] == "failed"
        and source["inspection_error"] == "MEDIA_INVALID"
    )
    assert (app_settings.data_dir / receipt["path"]).read_bytes() == invalid


def test_cancel_queued_probe_never_runs_tool(
    client: TestClient, app_settings: Settings, monkeypatch: Any
) -> None:
    receipt = upload(client, b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42")
    path = "/api/v1/sources/" + receipt["id"]
    job_id = client.post(path + "/inspect").json()["job_id"]
    assert client.post("/api/v1/jobs/" + job_id + "/cancel").json()["cancel_requested"]

    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("Cancelled work must not invoke ffprobe")

    monkeypatch.setattr(FfprobeInspector, "inspect", forbidden)
    process(client, app_settings)
    assert client.get("/api/v1/jobs/" + job_id).json()["status"] == "cancelled"
    assert client.get(path).json()["metadata"] is None


def test_missing_and_invalid_source_identifiers(client: TestClient) -> None:
    assert client.get("/api/v1/sources/src_" + "a" * 32).status_code == 404
    assert (
        client.post("/api/v1/sources/src_" + "a" * 32 + "/inspect").status_code == 404
    )
    assert client.get("/api/v1/sources/src_bad:stream").status_code == 422
