import hashlib
from pathlib import Path

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

from backend.tests.contract.test_audio_extraction import run_audio
from backend.tests.contract.test_proxy_generation import inspected, run_proxy
from backend.tests.contract.test_source_inspection import client

__all__ = ["client"]


def test_registry_marks_sources_protected_and_derived_regenerable(
    client: TestClient, app_settings: Settings, tmp_path: Path
) -> None:
    source = inspected(client, app_settings, tmp_path)
    source_endpoint = f"/api/v1/sources/{source['id']}"
    client.post(source_endpoint + "/audio")
    run_audio(client, app_settings)
    client.post(source_endpoint + "/proxy")
    run_proxy(client, app_settings)
    original = (app_settings.data_dir / source["path"]).read_bytes()
    endpoint = f"/api/v1/projects/{source['project_id']}/artifacts"
    response = client.get(endpoint)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["project_id"] == source["project_id"]
    assert data["artifact_ttl_days"] == 30
    assert len(data["sources"]) == 1
    registered_source = data["sources"][0]
    assert registered_source["id"] == source["id"]
    assert registered_source["retention_class"] == "protected"
    assert registered_source["sha256"] == hashlib.sha256(original).hexdigest()
    assert registered_source["size_bytes"] == len(original)
    assert {artifact["kind"] for artifact in data["artifacts"]} == {
        "audio",
        "preview",
    }
    for artifact in data["artifacts"]:
        assert artifact["retention_class"] == "regenerable"
        assert artifact["source_id"] == source["id"]
        assert artifact["path"].startswith(f"projects/{source['project_id']}/derived/")
        assert (app_settings.data_dir / artifact["path"]).is_file()
    totals = {entry["retention_class"]: entry for entry in data["totals"]}
    assert totals["protected"]["count"] == 1
    assert totals["protected"]["size_bytes"] == len(original)
    assert totals["regenerable"]["count"] == 2
    assert totals["regenerable"]["size_bytes"] == sum(
        artifact["size_bytes"] for artifact in data["artifacts"]
    )
    assert (app_settings.data_dir / source["path"]).read_bytes() == original
    with TestClient(
        create_app(app_settings), base_url="http://127.0.0.1:8000"
    ) as restarted:
        assert restarted.get(endpoint).json() == data


def test_empty_project_missing_project_and_validation(
    client: TestClient, app_settings: Settings
) -> None:
    project = client.post("/api/v1/projects", json={"name": "Registry"}).json()["id"]
    empty = client.get(f"/api/v1/projects/{project}/artifacts")
    assert empty.status_code == 200, empty.text
    data = empty.json()
    assert data["sources"] == [] and data["artifacts"] == []
    assert data["artifact_ttl_days"] == 30
    assert all(entry["count"] == 0 for entry in data["totals"])
    assert (
        client.get("/api/v1/projects/prj_" + "a" * 32 + "/artifacts").status_code == 404
    )
    assert client.get("/api/v1/projects/bad:id/artifacts").status_code == 422
    assert client.delete(f"/api/v1/projects/{project}").status_code == 204
    assert client.get(f"/api/v1/projects/{project}/artifacts").status_code == 404
    assert (
        client.delete(
            f"/api/v1/projects/{project}",
            params={"purge": True, "confirmation": project},
        ).status_code
        == 204
    )
    assert client.get(f"/api/v1/projects/{project}/artifacts").status_code == 404


def test_registry_reports_configured_ttl(app_settings: Settings) -> None:
    settings = app_settings.model_copy(update={"artifact_ttl_days": 7})
    with TestClient(
        create_app(settings),
        base_url="http://127.0.0.1:8000",
        headers={"X-Requested-With": "clipforge"},
    ) as scoped:
        project = scoped.post("/api/v1/projects", json={"name": "TTL"}).json()["id"]
        data = scoped.get(f"/api/v1/projects/{project}/artifacts").json()
        assert data["artifact_ttl_days"] == 7


def test_purge_removes_registry_rows_but_preserves_files(
    client: TestClient, app_settings: Settings, tmp_path: Path
) -> None:
    source = inspected(client, app_settings, tmp_path)
    client.post(f"/api/v1/sources/{source['id']}/audio")
    run_audio(client, app_settings)
    original = (app_settings.data_dir / source["path"]).read_bytes()
    endpoint = f"/api/v1/projects/{source['project_id']}/artifacts"
    artifact_path = client.get(endpoint).json()["artifacts"][0]["path"]
    artifact_file = app_settings.data_dir / artifact_path
    assert artifact_file.is_file()
    project = f"/api/v1/projects/{source['project_id']}"
    assert client.delete(project).status_code == 204
    assert (
        client.delete(
            project,
            params={"purge": True, "confirmation": source["project_id"]},
        ).status_code
        == 204
    )
    assert client.get(endpoint).status_code == 404
    assert artifact_file.is_file()
    assert (app_settings.data_dir / source["path"]).read_bytes() == original
