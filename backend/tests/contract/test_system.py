from typing import Any

from app.adapters.diagnostics import WindowsResourceMonitor
from app.config import Settings
from app.main import create_app
from app.modules.system.models import Diagnostics, ResourceSnapshot
from fastapi.testclient import TestClient
from sqlalchemy import text


def test_system_endpoints_and_startup_snapshot(app_settings: Settings) -> None:
    app = create_app(app_settings)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        with app.state.services.database.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT COUNT(*) FROM system_snapshots")
                ).scalar_one()
                == 1
            )
        report = Diagnostics.model_validate(
            client.get("/api/v1/system/diagnostics").json()
        )
        assert report.cpu.model == "test CPU"
        assert report.recommended_profile == "low-resource"
        resource = ResourceSnapshot.model_validate(
            client.get("/api/v1/system/resources").json()
        )
        assert resource.memory.available_bytes == 1000000000
        assert resource.ollama.residency_known is False
        with app.state.services.database.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT COUNT(*) FROM system_snapshots")
                ).scalar_one()
                == 2
            )


def test_resource_measurement_failure_is_actionable(
    app_settings: Settings, monkeypatch: Any
) -> None:
    with TestClient(
        create_app(app_settings), base_url="http://127.0.0.1:8000"
    ) as client:

        def unavailable(self: object) -> None:
            raise OSError("private OS details")

        monkeypatch.setattr(WindowsResourceMonitor, "resources", unavailable)
        response = client.get("/api/v1/system/resources")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "MEMORY_UNAVAILABLE"
        assert "private OS details" not in response.text
