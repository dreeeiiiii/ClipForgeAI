import time
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from app.adapters.artifacts import SqliteArtifactRegistry
from app.adapters.jobs import SqliteJobStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.database import create_database, migrate_database
from sqlalchemy import Engine, text
from worker.runner import verify_registered_artifacts

PROJECT = "prj_verify1"


def seed_artifact(jobs: SqliteJobStore, path: str) -> str:
    now = time.time()
    job_id = "job_" + uuid4().hex
    artifact_id = "art_" + uuid4().hex
    with jobs.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT OR IGNORE INTO projects(id,name,settings,created_at,updated_at) "
                "VALUES(:id,'Verify','{}',:now,:now)"
            ),
            {"id": PROJECT, "now": now},
        )
        connection.execute(
            text(
                "INSERT INTO jobs(id,project_id,type,input_json,created_at,updated_at) "
                "VALUES(:id,:project,'extract_audio','{}',:now,:now)"
            ),
            {"id": job_id, "project": PROJECT, "now": now},
        )
        connection.execute(
            text(
                "INSERT INTO artifacts(id,job_id,stage,kind,path,sha256,size_bytes,"
                "schema_version,created_at) VALUES(:id,:job,'extract_audio','audio',"
                ":path,:sha,1,'1',:now)"
            ),
            {
                "id": artifact_id,
                "job": job_id,
                "path": path,
                "sha": "a" * 64,
                "now": now,
            },
        )
    return artifact_id


@pytest.fixture
def registry_env(
    app_settings: Settings,
) -> Iterator[tuple[SqliteArtifactRegistry, Engine, Workspace]]:
    workspace = Workspace(app_settings.data_dir)
    workspace.initialize()
    engine = create_database(workspace.resolve("clipforge.db", write=True))
    migrate_database(engine)
    registry = SqliteArtifactRegistry(SqliteJobStore(engine), workspace)
    yield registry, engine, workspace
    engine.dispose()


def test_verify_missing_reports_absent_and_invalid_paths(
    registry_env: tuple[SqliteArtifactRegistry, Engine, Workspace],
) -> None:
    registry, _engine, workspace = registry_env
    workspace.initialize_project(PROJECT)
    present = workspace.resolve(f"projects/{PROJECT}/derived/present.wav")
    present.write_bytes(b"present")
    present_id = seed_artifact(registry.jobs, f"projects/{PROJECT}/derived/present.wav")
    absent_id = seed_artifact(registry.jobs, f"projects/{PROJECT}/derived/absent.wav")
    escape_id = seed_artifact(registry.jobs, "../../escape.wav")
    absolute_id = seed_artifact(registry.jobs, "C:/escape.wav")
    missing = registry.verify_missing()
    found = {entry.id: entry.reason for entry in missing}
    assert present_id not in found
    assert found == {
        absent_id: "missing",
        escape_id: "invalid_path",
        absolute_id: "invalid_path",
    }
    assert present.read_bytes() == b"present"


def test_worker_startup_verification_reports_without_deleting(
    registry_env: tuple[SqliteArtifactRegistry, Engine, Workspace],
    tmp_path: Path,
) -> None:
    registry, _engine, workspace = registry_env
    workspace.initialize_project(PROJECT)
    outside = tmp_path / "outside-sentinel.txt"
    outside.write_text("preserve", encoding="utf-8")
    source_file = workspace.resolve(f"projects/{PROJECT}/sources/src_preserve.mp4")
    source_file.write_bytes(b"source-bytes")
    derived = workspace.resolve(f"projects/{PROJECT}/derived/kept.wav")
    derived.write_bytes(b"derived-bytes")
    kept_id = seed_artifact(registry.jobs, f"projects/{PROJECT}/derived/kept.wav")
    gone_id = seed_artifact(registry.jobs, f"projects/{PROJECT}/derived/gone.wav")
    reported = verify_registered_artifacts(registry.jobs, workspace)
    assert set(reported) == {gone_id}
    assert kept_id not in reported
    assert outside.read_text(encoding="utf-8") == "preserve"
    assert source_file.read_bytes() == b"source-bytes"
    assert derived.read_bytes() == b"derived-bytes"


def test_verify_missing_skips_missing_source_container(
    registry_env: tuple[SqliteArtifactRegistry, Engine, Workspace],
) -> None:
    registry, _engine, _workspace = registry_env
    source_id = seed_artifact(registry.jobs, f"projects/{PROJECT}/sources/gone.mp4")
    missing = registry.verify_missing()
    assert [entry.id for entry in missing] == [source_id]
    assert missing[0].reason == "missing"
