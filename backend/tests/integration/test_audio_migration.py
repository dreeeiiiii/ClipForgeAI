from pathlib import Path

from alembic import command
from alembic.config import Config
from app.config import REPOSITORY_ROOT
from app.database import create_database, migrate_database
from sqlalchemy import text


def test_audio_migration_preserves_existing_artifacts(tmp_path: Path) -> None:
    engine = create_database(tmp_path / "audio-upgrade.db")
    config = Config()
    config.set_main_option(
        "script_location", str(REPOSITORY_ROOT / "backend/migrations")
    )
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "006_source_metadata")
        connection.execute(
            text(
                "INSERT INTO projects(id,name,settings,created_at,updated_at) VALUES('prj_old','Old','{}',0,0)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO jobs(id,project_id,type,created_at,updated_at) VALUES('job_old','prj_old','fixture',0,0)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO artifacts(id,job_id,stage,kind,path,sha256,size_bytes,schema_version,created_at) "
                "VALUES('art_old','job_old','fixture','fixture','projects/prj_old/artifacts/old.json','old-hash',123,'1',0)"
            )
        )
    migrate_database(engine)
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT path,sha256,size_bytes,cache_key,metadata_json FROM artifacts WHERE id='art_old'"
            )
        ).one()
        assert tuple(row) == (
            "projects/prj_old/artifacts/old.json",
            "old-hash",
            123,
            None,
            None,
        )
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
    engine.dispose()
