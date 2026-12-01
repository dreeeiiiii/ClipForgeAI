from pathlib import Path

import pytest
from app.database import create_database, migrate_database, verify_database
from sqlalchemy import inspect, text
from sqlalchemy.exc import DatabaseError, IntegrityError


def test_migration_wal_foreign_keys_and_restart(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    engine = create_database(path)
    migrate_database(engine)
    assert set(inspect(engine).get_table_names()) == {
        "projects",
        "jobs",
        "artifacts",
        "job_events",
        "system_snapshots",
        "sources",
        "alembic_version",
    }
    for _ in range(2):
        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql("PRAGMA journal_mode").scalar_one() == "wal"
            )
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert (
                connection.exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 5000
            )
        engine.dispose()
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO jobs(id, project_id, type, created_at, updated_at) VALUES('job_bad', 'missing', 'pipeline', 0, 0)"
            )
        )
    migrate_database(engine)
    verify_database(engine)
    engine.dispose()


def test_missing_and_corrupt_databases_fail_without_deletion(tmp_path: Path) -> None:
    engine = create_database(tmp_path / "empty.db")
    with pytest.raises(RuntimeError, match="not initialized"):
        verify_database(engine)
    engine.dispose()
    path = tmp_path / "corrupt.db"
    original = b"this is not a database" * 100
    path.write_bytes(original)
    engine = create_database(path)
    with pytest.raises(DatabaseError):
        verify_database(engine)
    engine.dispose()
    assert path.read_bytes() == original


def test_upload_migration_preserves_existing_project(tmp_path: Path) -> None:
    from alembic import command
    from alembic.config import Config
    from app.config import REPOSITORY_ROOT

    engine = create_database(tmp_path / "upgrade.db")
    config = Config()
    config.set_main_option(
        "script_location", str(REPOSITORY_ROOT / "backend/migrations")
    )
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "003_system_snapshots")
        connection.execute(
            text(
                "INSERT INTO projects(id,name,settings,created_at,updated_at) "
                "VALUES('prj_existing','Keep me','{}',0,0)"
            )
        )
    migrate_database(engine)
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT name FROM projects WHERE id='prj_existing'")
            ).scalar_one()
            == "Keep me"
        )
        assert (
            connection.execute(text("SELECT COUNT(*) FROM sources")).scalar_one() == 0
        )
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
    engine.dispose()


def test_import_migration_preserves_existing_uploads(tmp_path: Path) -> None:
    from alembic import command
    from alembic.config import Config
    from app.config import REPOSITORY_ROOT

    engine = create_database(tmp_path / "import-upgrade.db")
    config = Config()
    config.set_main_option(
        "script_location", str(REPOSITORY_ROOT / "backend/migrations")
    )
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "004_uploaded_sources")
        connection.execute(
            text(
                "INSERT INTO projects(id,name,settings,created_at,updated_at) VALUES('prj_old','Old','{}',0,0)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO jobs(id,project_id,type,created_at,updated_at) VALUES('job_old','prj_old','pipeline',0,0)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO sources(id,project_id,kind,original_ref,path,sha256,size_bytes,media_type,ingest_status,created_at) VALUES('src_old','prj_old','upload','owner.mp4','projects/prj_old/sources/owner.mp4','hash',1,'video/mp4','uploaded',0)"
            )
        )
    migrate_database(engine)
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT original_ref FROM sources WHERE id='src_old'")
            ).scalar_one()
            == "owner.mp4"
        )
        assert (
            connection.execute(
                text("SELECT job_id FROM sources WHERE id='src_old'")
            ).scalar_one()
            is None
        )
        assert (
            connection.execute(
                text("SELECT input_json FROM jobs WHERE id='job_old'")
            ).scalar_one()
            == "{}"
        )
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
    engine.dispose()


def test_metadata_migration_preserves_import_association(tmp_path: Path) -> None:
    from alembic import command
    from alembic.config import Config
    from app.config import REPOSITORY_ROOT

    engine = create_database(tmp_path / "metadata-upgrade.db")
    config = Config()
    config.set_main_option(
        "script_location", str(REPOSITORY_ROOT / "backend/migrations")
    )
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "005_source_import_jobs")
        connection.execute(
            text(
                "INSERT INTO projects(id,name,settings,created_at,updated_at) VALUES('prj_old','Old','{}',0,0)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO jobs(id,project_id,type,input_json,created_at,updated_at) VALUES('job_old','prj_old','ingest_youtube','{}',0,0)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO sources(id,project_id,kind,original_ref,path,sha256,size_bytes,media_type,ingest_status,created_at,job_id) VALUES('src_old','prj_old','youtube','fixture','projects/prj_old/sources/a.mp4','hash',1,'video/mp4','downloaded',0,'job_old')"
            )
        )
    migrate_database(engine)
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT job_id,duration_ms,media_metadata,inspection_job_id FROM sources WHERE id='src_old'"
            )
        ).one()
        assert row[0] == "job_old" and list(row[1:]) == [None, None, None]
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
    engine.dispose()
