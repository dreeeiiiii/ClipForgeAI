import _winapi
import time
from pathlib import Path
from uuid import uuid4

import pytest
from app.adapters.artifacts import SqliteArtifactRegistry
from app.adapters.jobs import SqliteJobStore
from app.adapters.workspace import PathValidationError, Workspace
from app.config import Settings
from app.database import create_database, migrate_database
from app.domain.retention import RetentionClass, retention_class
from sqlalchemy import text

HOSTILE_PATHS = [
    "../evil",
    "projects/prj_x/sources/../../evil",
    "projects/prj_x/sources/../derived/x",
    "C:/outside/x.mp4",
    "\\\\host\\share\\x.mp4",
    "projects/prj_x/derived/file.mp4:stream",
    "projects/prj_x/derived/../../../clipforge.db",
    "",
    "CON.mp4",
]


@pytest.mark.parametrize("path", HOSTILE_PATHS)
def test_hostile_paths_are_never_deletable(path: str) -> None:
    classified = retention_class(path)
    assert classified not in {
        RetentionClass.REGENERABLE,
        RetentionClass.USER_OUTPUT,
        RetentionClass.SCRATCH,
        RetentionClass.LOGS,
    }


@pytest.mark.parametrize(
    "path",
    [
        "projects/prj_x/sources/f.mp4",
        "projects/prj_x/SOURCES/f.mp4",
        "Sources/f",
        "projects/prj_x/sources/../../evil",
    ],
)
def test_sources_paths_are_protected_or_refused(path: str) -> None:
    assert retention_class(path) in {None, RetentionClass.PROTECTED}


@pytest.mark.parametrize(
    "path",
    ["projects/prj_x/sources/f.mp4", "projects/prj_x/SOURCES/f.mp4"],
)
def test_write_guard_and_classification_agree(tmp_path: Path, path: str) -> None:
    workspace = Workspace(tmp_path)
    with pytest.raises(PathValidationError):
        workspace.resolve(path, write=True)
    assert retention_class(path) is RetentionClass.PROTECTED
    assert workspace.resolve(path).name  # read access remains allowed


def test_verify_missing_refuses_junction_artifact_paths(
    app_settings: Settings, tmp_path: Path
) -> None:
    workspace = Workspace(app_settings.data_dir)
    workspace.initialize()
    engine = create_database(workspace.resolve("clipforge.db", write=True))
    migrate_database(engine)
    jobs = SqliteJobStore(engine)
    project = "prj_junction1"
    workspace.initialize_project(project)
    outside = tmp_path / "junction-outside"
    outside.mkdir()
    sentinel = outside / "sentinel.txt"
    sentinel.write_text("preserve", encoding="utf-8")
    derived = app_settings.data_dir / f"projects/{project}/derived"
    derived.rmdir()
    _winapi.CreateJunction(str(outside), str(derived))
    now = time.time()
    job_id = "job_" + uuid4().hex
    artifact_id = "art_" + uuid4().hex
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO projects(id,name,settings,created_at,updated_at) "
                    "VALUES(:id,'Junction','{}',:now,:now)"
                ),
                {"id": project, "now": now},
            )
            connection.execute(
                text(
                    "INSERT INTO jobs(id,project_id,type,input_json,created_at,updated_at) "
                    "VALUES(:id,:project,'extract_audio','{}',:now,:now)"
                ),
                {"id": job_id, "project": project, "now": now},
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
                    "path": f"projects/{project}/derived/through-junction.wav",
                    "sha": "b" * 64,
                    "now": now,
                },
            )
        missing = SqliteArtifactRegistry(jobs, workspace).verify_missing()
        assert [(entry.id, entry.reason) for entry in missing] == [
            (artifact_id, "invalid_path")
        ]
        assert list(outside.iterdir()) == [sentinel]
        assert sentinel.read_text(encoding="utf-8") == "preserve"
    finally:
        engine.dispose()
        derived.rmdir()
