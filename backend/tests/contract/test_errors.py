from typing import Any

import pytest
from app.api.errors import ErrorEnvelope
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.mark.parametrize("cursor", ["-1", "not-a-number", str(2**70)])
def test_invalid_event_cursors_use_validation_envelope(
    app_settings: Settings, cursor: str
) -> None:
    with TestClient(
        create_app(app_settings), base_url="http://127.0.0.1:8000"
    ) as client:
        response = client.get("/api/v1/events", headers={"Last-Event-ID": cursor})
        assert response.status_code == 422
        error = ErrorEnvelope.model_validate(response.json()).error
        assert error.code == "VALIDATION_ERROR"
        assert error.detail and error.trace_id


def test_http_errors_follow_same_envelope(app_settings: Settings) -> None:
    with TestClient(
        create_app(app_settings), base_url="http://127.0.0.1:8000"
    ) as client:
        for path in ["/api/v1/missing", "/assets/missing.js"]:
            response = client.get(path)
            assert response.status_code == 404
            assert (
                ErrorEnvelope.model_validate(response.json()).error.code == "NOT_FOUND"
            )
        response = client.post(
            "/api/v1/health", headers={"X-Requested-With": "clipforge"}
        )
        assert response.status_code == 405
        assert (
            ErrorEnvelope.model_validate(response.json()).error.code
            == "METHOD_NOT_ALLOWED"
        )


def test_unexpected_errors_are_redacted(
    app_settings: Settings, monkeypatch: Any
) -> None:
    with TestClient(
        create_app(app_settings),
        base_url="http://127.0.0.1:8000",
        raise_server_exceptions=False,
    ) as client:

        def failure(*args: object) -> None:
            raise RuntimeError("private internal details")

        monkeypatch.setattr(client.app.state.services.system, "resources", failure)
        response = client.get("/api/v1/system/resources")
        assert response.status_code == 500
        assert (
            ErrorEnvelope.model_validate(response.json()).error.code == "INTERNAL_ERROR"
        )
        assert "private internal details" not in response.text
