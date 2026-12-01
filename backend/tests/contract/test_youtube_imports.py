from collections.abc import Iterator

import pytest
from app.config import Settings
from app.domain.imports import IMPORT_NOTICE_VERSION
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import text

VALID = {
    "kind": "youtube",
    "url": "https://youtu.be/testvideo01",
    "authorized": True,
    "notice_version": IMPORT_NOTICE_VERSION,
}


@pytest.fixture
def client(app_settings: Settings) -> Iterator[TestClient]:
    with TestClient(
        create_app(app_settings),
        base_url="http://127.0.0.1:8000",
        headers={"X-Requested-With": "clipforge"},
    ) as session:
        yield session


def project(client: TestClient) -> str:
    return client.post("/api/v1/projects", json={"name": "URL import"}).json()["id"]


def test_acknowledged_import_is_durable_queued_work(
    client: TestClient, app_settings: Settings
) -> None:
    notice = client.get("/api/v1/source-import/authorization").json()
    assert notice["version"] == IMPORT_NOTICE_VERSION and "authorized" in notice["text"]
    pid = project(client)
    response = client.post(f"/api/v1/projects/{pid}/sources", json=VALID)
    assert response.status_code == 202, response.text
    body = response.json()
    assert body["status"] == "queued" and body["source_id"] is None
    assert client.get("/api/v1/jobs/" + body["job_id"]).json() == body
    with client.app.state.services.database.connect() as connection:
        stored = connection.execute(
            text("SELECT input_json FROM jobs WHERE id=:id"), {"id": body["job_id"]}
        ).scalar_one()
        assert '"authorized": true' in stored and IMPORT_NOTICE_VERSION in stored
        assert "https://www.youtube.com/watch?v=testvideo01" in stored
    assert not list((app_settings.data_dir / "tmp").iterdir())
    assert client.delete(f"/api/v1/projects/{pid}").status_code == 409
    assert client.post(f"/api/v1/jobs/{body['job_id']}/cancel").status_code == 202
    with client.app.state.services.database.connect() as connection:
        assert (
            connection.execute(
                text("SELECT cancel_requested FROM jobs WHERE id=:id"),
                {"id": body["job_id"]},
            ).scalar_one()
            == 1
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"authorized": False},
        {"authorized": 1},
        {"authorized": "true"},
        {"notice_version": "old"},
        {"shell": "anything"},
    ],
)
def test_permission_is_explicit_and_options_are_not_accepted(
    client: TestClient, changes: dict[str, object]
) -> None:
    response = client.post(
        f"/api/v1/projects/{project(client)}/sources", json={**VALID, **changes}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/a",
        "https://youtube.com.attacker.example/",
        "https://youtube.com/playlist?list=foo",
        "https://youtube.com/watch?v=foo",
        "https://user@youtube.com/watch?v=testvideo01",
    ],
)
def test_bad_urls_never_enqueue(client: TestClient, url: str) -> None:
    response = client.post(
        f"/api/v1/projects/{project(client)}/sources", json={**VALID, "url": url}
    )
    assert response.status_code == 400
    with client.app.state.services.database.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM jobs")).scalar_one() == 0


def test_queue_limit_missing_project_and_json_limit(client: TestClient) -> None:
    pid = project(client)
    path = f"/api/v1/projects/{pid}/sources"
    for _ in range(5):
        assert client.post(path, json=VALID).status_code == 202
    refusal = client.post(path, json=VALID)
    assert (
        refusal.status_code == 503 and refusal.json()["error"]["code"] == "QUEUE_FULL"
    )
    assert (
        client.post("/api/v1/projects/prj_missing/sources", json=VALID).status_code
        == 404
    )
    assert (
        client.post(
            path, content=b"x" * 8193, headers={"Content-Type": "application/json"}
        ).status_code
        == 400
    )
    assert client.get("/api/v1/jobs/job_" + "a" * 32).status_code == 404
    assert client.get("/api/v1/jobs/../bad").status_code != 200
