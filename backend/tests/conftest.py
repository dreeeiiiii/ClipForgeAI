from pathlib import Path
from typing import Any

import pytest
from app.adapters.diagnostics import WindowsResourceMonitor
from app.config import Settings
from app.database import create_database, migrate_database
from app.modules.system.models import Diagnostics, ResourceSnapshot


@pytest.fixture
def app_settings(tmp_path: Path, monkeypatch: Any) -> Settings:
    report = Diagnostics.model_validate(
        {
            "captured_at": "2026-11-26T00:00:00Z",
            "memory": {
                "total_bytes": 7866085376,
                "available_bytes": 1000000000,
                "commit_limit_bytes": 10000000000,
                "commit_available_bytes": 2000000000,
            },
            "storage": [
                {
                    "path": str(tmp_path),
                    "free_bytes": 10000000000,
                    "total_bytes": 20000000000,
                }
            ],
            "ollama": {
                "reachable": False,
                "version": None,
                "models": [],
                "resident_models": [],
                "models_known": False,
                "residency_known": False,
            },
            "cpu": {
                "model": "test CPU",
                "physical_cores": 6,
                "logical_threads": 12,
                "architecture": "AMD64",
            },
            "gpu": [],
            "ffmpeg": {
                "path": None,
                "version": None,
                "build_configuration": None,
                "libass": False,
                "libx264": False,
                "libx265": False,
                "hwaccels": [],
                "encoders": {},
            },
            "os": "Windows fixture",
            "recommended_profile": "low-resource",
            "warnings": ["Fixture tools unavailable"],
        }
    )
    monkeypatch.setattr(
        WindowsResourceMonitor, "snapshot", lambda self: report.model_copy(deep=True)
    )
    monkeypatch.setattr(
        WindowsResourceMonitor,
        "resources",
        lambda self: ResourceSnapshot.model_validate(report.model_dump()),
    )
    engine = create_database(tmp_path / "clipforge.db")
    migrate_database(engine)
    engine.dispose()
    return Settings(_env_file=None, data_dir=tmp_path)
