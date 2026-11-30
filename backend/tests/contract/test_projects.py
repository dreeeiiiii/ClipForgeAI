from collections.abc import Iterator

import pytest
from app.api.errors import ErrorEnvelope
from app.config import Settings
from app.main import create_app
from app.modules.projects.models import ProjectPage, ProjectResponse
from fastapi.testclient import TestClient

BASE = "/api/v1/projects"


@pytest.fixture
def client(app_settings: Settings) -> Iterator[TestClient]:
    with TestClient(
        create_app(app_settings),
        base_url="http://127.0.0.1:8000",
        headers={"X-Requested-With": "clipforge"},
    ) as session:
        yield session


def test_project_lifecycle_and_explicit_purge(client: TestClient) -> None:
    response = client.post(BASE, json={"name": "  My recording  "})
    assert response.status_code == 201
    created = ProjectResponse.model_validate(response.json())
    assert created.name == "My recording"
    assert created.created_at.tzinfo is not None
    assert created.status == "new" and created.settings == {}
    path = f"{BASE}/{created.id}"
    assert client.get(path).json() == response.json()
    assert client.patch(path, json={"name": "Renamed"}).json()["name"] == "Renamed"
    refused = client.delete(path, params={"purge": "true"})
    assert refused.status_code == 409
    assert ErrorEnvelope.model_validate(refused.json()).error.code == "PROJECT_CONFLICT"
    assert client.delete(path).status_code == 204
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.patch(path, json={"name": "Hidden"}).status_code == 404
    assert client.get(BASE).json() == {"items": [], "next_cursor": None}
    deleted = client.get(path, params={"include_deleted": "true"}).json()
    assert deleted["deleted_at"] is not None
    assert (
        len(client.get(BASE, params={"include_deleted": "true"}).json()["items"]) == 1
    )
    assert (
        client.delete(
            path, params={"purge": "true", "confirmation": "prj_other"}
        ).status_code
        == 409
    )
    assert (
        client.delete(
            path, params={"purge": "true", "confirmation": created.id}
        ).status_code
        == 204
    )
    missing = client.get(path, params={"include_deleted": "true"})
    assert missing.status_code == 404
    assert (
        ErrorEnvelope.model_validate(missing.json()).error.code == "PROJECT_NOT_FOUND"
    )


def test_pagination_and_restart_persistence(
    client: TestClient, app_settings: Settings
) -> None:
    ids = [
        client.post(BASE, json={"name": f"Project {i}"}).json()["id"] for i in range(4)
    ]
    first = ProjectPage.model_validate(client.get(BASE, params={"limit": 2}).json())
    assert [item.id for item in first.items] == sorted(ids)[:2]
    assert first.next_cursor == first.items[-1].id
    second = ProjectPage.model_validate(
        client.get(BASE, params={"limit": 2, "cursor": first.next_cursor}).json()
    )
    assert [item.id for item in second.items] == sorted(ids)[2:]
    assert second.next_cursor is None
    with TestClient(
        create_app(app_settings), base_url="http://127.0.0.1:8000"
    ) as restarted:
        assert len(restarted.get(BASE).json()["items"]) == 4


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": ""},
        {"name": "   "},
        {"name": "a" * 201},
        {"name": 12},
        {"name": "unsafe\x00"},
        {"name": "line\nbreak"},
        {"name": "ok", "settings": {"unknown": True}},
        {"name": "ok", "path": "../escape"},
    ],
)
def test_invalid_names_and_unknown_fields(
    client: TestClient, body: dict[str, object]
) -> None:
    for method, path in [(client.post, BASE), (client.patch, BASE + "/prj_missing")]:
        response = method(path, json=body)
        assert response.status_code == 422
        assert ErrorEnvelope.model_validate(response.json()).error.detail


@pytest.mark.parametrize(
    "query", ["limit=0", "limit=101", "cursor=../outside", "cursor=" + "a" * 100]
)
def test_invalid_pagination(client: TestClient, query: str) -> None:
    assert client.get(BASE + "?" + query).status_code == 422


def test_names_are_display_data_and_ids_are_validated(
    client: TestClient, app_settings: Settings
) -> None:
    name = "../outside'; DROP TABLE projects; --"
    created = client.post(BASE, json={"name": name}).json()
    assert created["name"] == name
    assert client.get(BASE).json()["items"][0]["id"] == created["id"]
    assert not (app_settings.data_dir / "projects" / name).exists()
    assert client.get(BASE + "/C:outside").status_code == 422
    assert client.delete(BASE + "/prj_missing").status_code == 404
    assert (
        client.post(
            BASE, json={"name": "Other"}, headers={"Origin": "https://hostile.example"}
        ).status_code
        == 400
    )
