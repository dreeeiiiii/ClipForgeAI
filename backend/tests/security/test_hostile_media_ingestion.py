from collections.abc import Iterator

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


@pytest.mark.parametrize(
    "name", ["../../escape.mp4", "..\\..\\escape.mp4", "C:\\escape.mp4"]
)
def test_traversal_names_never_escape_generated_source_path(
    client: TestClient, app_settings: Settings, name: str
) -> None:
    project = client.post("/api/v1/projects", json={"name": "Hostile media"}).json()[
        "id"
    ]
    response = client.post(
        f"/api/v1/projects/{project}/sources",
        params={"filename": name},
        content=b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42safe",
        headers={"Content-Type": "video/mp4"},
    )
    assert response.status_code == 201
    receipt = response.json()
    assert receipt["original_ref"] == name
    assert receipt["path"] == f"projects/{project}/sources/{receipt['id']}.mp4"
    assert (app_settings.data_dir / receipt["path"]).is_file()
    assert not (app_settings.data_dir / "escape.mp4").exists()
    assert list((app_settings.data_dir / "tmp").iterdir()) == []


def test_ads_filename_is_rejected_without_partial_files(
    client: TestClient, app_settings: Settings
) -> None:
    project = client.post("/api/v1/projects", json={"name": "Hostile media"}).json()[
        "id"
    ]
    response = client.post(
        f"/api/v1/projects/{project}/sources",
        params={"filename": "safe.mp4:stream"},
        content=b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42safe",
        headers={"Content-Type": "video/mp4"},
    )
    assert response.status_code == 400
    assert list((app_settings.data_dir / "tmp").iterdir()) == []
    assert not list((app_settings.data_dir / "projects").rglob("src_*"))


def test_signature_valid_malformed_media_fails_inspection_without_downstream_artifacts(
    client: TestClient, app_settings: Settings
) -> None:
    project = client.post("/api/v1/projects", json={"name": "Malformed media"}).json()[
        "id"
    ]
    payload = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42not-a-container"
    response = client.post(
        f"/api/v1/projects/{project}/sources?filename=broken.mp4",
        content=payload,
        headers={"Content-Type": "video/mp4"},
    )
    assert response.status_code == 201
    source = response.json()
    endpoint = f"/api/v1/sources/{source['id']}"
    assert client.post(endpoint + "/inspect").status_code == 202
    jobs = SqliteJobStore(client.app.state.services.database)
    worker = Worker(
        jobs,
        app_settings.data_dir / "hostile-media.lock",
        handlers={
            SOURCE_INSPECTION: SourceInspectionHandler(
                jobs,
                SqliteSourceInspectionStore(jobs),
                FfprobeInspector(Workspace(app_settings.data_dir), 10, 1),
            )
        },
    )
    job = jobs.claim(worker.worker_id)
    assert job is not None
    worker._run_job(job)
    assert client.get(f"/api/v1/jobs/{job.id}").json()["status"] == "failed"
    assert client.get(endpoint).json()["inspection_error"] == "MEDIA_INVALID"
    assert client.post(endpoint + "/audio").status_code == 409
    assert client.post(endpoint + "/proxy").status_code == 409
    assert (app_settings.data_dir / source["path"]).read_bytes() == payload
    assert list((app_settings.data_dir / "tmp").iterdir()) == []
    assert not list(
        (app_settings.data_dir / "projects" / project / "derived").iterdir()
    )
