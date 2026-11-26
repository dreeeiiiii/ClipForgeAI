from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_health_and_security_boundaries(app_settings: Settings) -> None:
    with TestClient(
        create_app(app_settings), base_url="http://127.0.0.1:8000"
    ) as client:
        assert client.get("/api/v1/health").json() == {"status": "ok", "database": "ok"}
        assert (
            client.get("/api/v1/health", headers={"Host": "localhost:8000"}).status_code
            == 200
        )
        for headers, code in [
            ({"Host": "evil.example"}, "INVALID_HOST"),
            ({"Host": "localhost:9999"}, "INVALID_HOST"),
            ({"Origin": "https://evil.example"}, "INVALID_ORIGIN"),
            ({"Origin": "null"}, "INVALID_ORIGIN"),
        ]:
            response = client.get("/api/v1/health", headers=headers)
            assert response.status_code == 400
            assert response.json()["error"]["code"] == code
            assert "access-control-allow-origin" not in response.headers
        assert client.post("/api/v1/health").status_code == 400
        assert (
            client.post(
                "/api/v1/health", headers={"X-Requested-With": "clipforge"}
            ).status_code
            == 405
        )


def test_separate_composition_roots(app_settings: Settings) -> None:
    first = create_app(app_settings.model_copy(update={"port": 8001}))
    second = create_app(app_settings.model_copy(update={"port": 8002}))
    assert first.state.services.settings.port == 8001
    assert second.state.services.settings.port == 8002
