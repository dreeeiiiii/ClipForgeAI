from pathlib import Path
from typing import Any

from app.adapters.diagnostics import WindowsResourceMonitor
from app.adapters.snapshots import SqliteSnapshotStore
from app.config import Settings
from app.database import create_database, migrate_database
from app.modules.system.service import SystemService
from sqlalchemy import text


def test_actual_snapshot_persists_without_model_changes(
    tmp_path: Path, monkeypatch: Any
) -> None:
    # Only native memory/disk probes run here; external tools are covered separately.
    from app.adapters import diagnostics as probes
    from app.modules.system.models import CpuInfo, Diagnostics

    monkeypatch.setattr(
        probes, "local_json", lambda *args: {"version": "fixture", "models": []}
    )
    resources = WindowsResourceMonitor(
        Settings(_env_file=None, data_dir=tmp_path)
    ).resources()
    monkeypatch.setattr(probes, "command", lambda *args, **kwargs: "ffmpeg fixture")
    snapshot = Diagnostics(
        **resources.model_dump(),
        cpu=CpuInfo(
            model="fixture", physical_cores=1, logical_threads=2, architecture="x64"
        ),
        gpu=[],
        ffmpeg=probes.ffmpeg_info([]),
        os="Windows",
        recommended_profile="low-resource",
    )

    class Monitor:
        def snapshot(self) -> Diagnostics:
            return snapshot

        def resources(self) -> Any:
            return resources

    engine = create_database(tmp_path / "snapshot.db")
    migrate_database(engine)
    service = SystemService(Monitor(), SqliteSnapshotStore(engine))
    assert service.diagnostics().memory.total_bytes > 0
    with engine.connect() as connection:
        saved = Diagnostics.model_validate_json(
            connection.execute(
                text("SELECT payload FROM system_snapshots")
            ).scalar_one()
        )
    assert saved.memory == snapshot.memory
    assert saved.ollama == snapshot.ollama
    engine.dispose()
