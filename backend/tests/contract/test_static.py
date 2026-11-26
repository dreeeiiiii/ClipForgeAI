from pathlib import Path

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_api_serves_spa_assets_and_navigation_without_exposing_data(
    app_settings: Settings, tmp_path: Path
) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>ClipForge fixture</html>")
    (dist / "assets/app.js").write_text("console.log('fixture')")
    app = create_app(app_settings, frontend_dir=dist)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        index = client.get("/")
        assert index.status_code == 200 and "ClipForge fixture" in index.text
        assert index.headers["cache-control"] == "no-cache"
        nested = client.get("/settings/diagnostics", headers={"Accept": "text/html"})
        assert nested.status_code == 200 and nested.text == index.text
        asset = client.get("/assets/app.js")
        assert (
            asset.status_code == 200 and "immutable" in asset.headers["cache-control"]
        )
        for path in [
            "/api/v1/missing",
            "/assets/missing.js",
            "/data/clipforge.db",
            "/.env",
        ]:
            response = client.get(path, headers={"Accept": "text/html"})
            assert response.status_code == 404, (path, response.text)
            assert "ClipForge fixture" not in response.text
        assert client.get("/api/v1/health").json()["database"] == "ok"


def test_unbuilt_frontend_is_actionable(app_settings: Settings, tmp_path: Path) -> None:
    with TestClient(
        create_app(app_settings, frontend_dir=tmp_path / "missing"),
        base_url="http://127.0.0.1:8000",
    ) as client:
        response = client.get("/")
        assert response.status_code == 503
        assert "Build the frontend" in response.json()["error"]["message"]
