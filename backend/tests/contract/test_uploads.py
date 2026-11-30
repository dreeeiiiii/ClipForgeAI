import asyncio
import hashlib
from collections.abc import Iterator
from typing import Any

import pytest
from app.api.errors import ErrorEnvelope
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import text

MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42" + b"payload" * 20


@pytest.fixture
def client(app_settings: Settings) -> Iterator[TestClient]:
    settings = app_settings.model_copy(
        update={"max_upload_bytes": 1024, "disk_floor_bytes": 0}
    )
    with TestClient(
        create_app(settings),
        base_url="http://127.0.0.1:8000",
        headers={"X-Requested-With": "clipforge"},
    ) as session:
        yield session


def project_path(client: TestClient) -> str:
    project = client.post("/api/v1/projects", json={"name": "Upload test"}).json()
    return f"/api/v1/projects/{project['id']}"


def test_upload_persists_receipt_and_preserves_sources_on_purge(
    client: TestClient, app_settings: Settings
) -> None:
    project = project_path(client)
    response = client.post(
        project + "/sources",
        params={"filename": "../../outside.mp4"},
        content=MP4,
        headers={"Content-Type": "video/mp4"},
    )
    assert response.status_code == 201, response.text
    receipt = response.json()
    assert receipt["original_ref"] == "../../outside.mp4"
    assert receipt["sha256"] == hashlib.sha256(MP4).hexdigest()
    assert receipt["size_bytes"] == len(MP4)
    assert receipt["kind"] == "upload" and receipt["ingest_status"] == "uploaded"
    assert "outside" not in receipt["path"]
    source = app_settings.data_dir / receipt["path"]
    assert source.read_bytes() == MP4
    assert list((app_settings.data_dir / "tmp").iterdir()) == []
    engine = client.app.state.services.database
    engine.dispose()
    with engine.connect() as connection:
        row = (
            connection.execute(
                text("SELECT * FROM sources WHERE id=:id"), {"id": receipt["id"]}
            )
            .mappings()
            .one()
        )
        assert row["sha256"] == receipt["sha256"] and row["path"] == receipt["path"]
        assert connection.execute(text("SELECT COUNT(*) FROM jobs")).scalar_one() == 0
    assert client.delete(project).status_code == 204
    assert client.delete(project, params={"purge": "true"}).status_code == 409
    assert (
        client.delete(
            project, params={"purge": "true", "confirmation": receipt["project_id"]}
        ).status_code
        == 204
    )
    with engine.connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM sources")).scalar_one() == 0
        )
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
    assert source.read_bytes() == MP4


@pytest.mark.parametrize(
    "name,mime,body",
    [
        ("bad.exe", "video/mp4", MP4),
        ("bad.mp4", "application/octet-stream", MP4),
        ("bad.mp4", "video/mp4", b"MZnot a video"),
        ("empty.mp4", "video/mp4", b""),
        ("audio.avi", "video/x-msvideo", b"RIFF\x00\x00\x00\x00WAVE"),
        ("fake.webm", "video/webm", MP4),
        ("fake.mov", "video/quicktime", MP4),
        ("bad\x00.mp4", "video/mp4", MP4),
    ],
)
def test_rejected_uploads_leave_no_files_or_rows(
    client: TestClient, app_settings: Settings, name: str, mime: str, body: bytes
) -> None:
    path = project_path(client)
    response = client.post(
        path + "/sources",
        params={"filename": name},
        content=body,
        headers={"Content-Type": mime},
    )
    assert response.status_code == 400
    assert ErrorEnvelope.model_validate(response.json()).error.code == "UPLOAD_INVALID"
    assert list((app_settings.data_dir / "tmp").iterdir()) == []
    assert not list((app_settings.data_dir / "projects").rglob("src_*"))
    with client.app.state.services.database.connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM sources")).scalar_one() == 0
        )


def test_declared_oversize_and_deleted_or_missing_project(client: TestClient) -> None:
    path = project_path(client)
    response = client.post(
        path + "/sources",
        params={"filename": "big.mp4"},
        content=b"x" * 1025,
        headers={"Content-Type": "video/mp4"},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "UPLOAD_TOO_LARGE"
    assert client.delete(path).status_code == 204
    for project in [path, "/api/v1/projects/prj_missing"]:
        response = client.post(
            project + "/sources?filename=a.mp4",
            content=MP4,
            headers={"Content-Type": "video/mp4"},
        )
        assert response.status_code == 404


def test_chunked_oversize_stops_reading_without_buffering(
    client: TestClient, app_settings: Settings
) -> None:
    path = project_path(client) + "/sources"
    received = 0
    messages: list[dict[str, Any]] = []

    async def run() -> None:
        async def receive() -> dict[str, Any]:
            nonlocal received
            received += 1
            assert received <= 3, "Application consumed beyond the size cap"
            return {
                "type": "http.request",
                "body": MP4 if received == 1 else b"x" * 600,
                "more_body": True,
            }

        async def send(message: dict[str, Any]) -> None:
            messages.append(message)

        await client.app(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"filename=chunked.mp4",
                "root_path": "",
                "headers": [
                    (b"host", b"127.0.0.1:8000"),
                    (b"x-requested-with", b"clipforge"),
                    (b"content-type", b"video/mp4"),
                ],
                "client": ("127.0.0.1", 1234),
                "server": ("127.0.0.1", 8000),
            },
            receive,
            send,
        )

    asyncio.run(run())
    assert (
        next(
            message for message in messages if message["type"] == "http.response.start"
        )["status"]
        == 413
    )
    assert received == 3
    assert list((app_settings.data_dir / "tmp").iterdir()) == []


def test_upload_origin_guard(client: TestClient) -> None:
    path = project_path(client)
    response = client.post(
        path + "/sources?filename=a.mp4",
        content=MP4,
        headers={"Content-Type": "video/mp4", "Origin": "https://hostile.example"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ORIGIN"


def test_exact_size_limit_and_forged_length(
    client: TestClient, app_settings: Settings
) -> None:
    path = project_path(client) + "/sources?filename=a.mp4"
    payload = MP4 + b"x" * (1024 - len(MP4))
    assert (
        client.post(
            path, content=payload, headers={"Content-Type": "video/mp4"}
        ).status_code
        == 201
    )
    for length in ["1", "-1", "nonsense"]:
        response = client.post(
            path,
            content=MP4,
            headers={"Content-Type": "video/mp4", "Content-Length": length},
        )
        assert response.status_code == 400
    response = client.post(
        path,
        content=b"x" * 1025,
        headers={"Content-Type": "video/mp4", "Content-Length": "1"},
    )
    assert response.status_code == 413
    assert not list((app_settings.data_dir / "tmp").iterdir())
