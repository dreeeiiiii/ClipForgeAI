"""SQLite connection policy and explicit, forward-only migration entrypoint."""

import sqlite3
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event, text

from app.config import REPOSITORY_ROOT

REVISION = "005_source_import_jobs"


def create_database(path: Path) -> Engine:
    engine = create_engine(
        "sqlite:///" + path.as_posix(), connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def configure(connection: sqlite3.Connection, record: object) -> None:
        cursor = connection.cursor()
        try:
            cursor.execute("PRAGMA busy_timeout=5000")
            if cursor.execute("PRAGMA journal_mode=WAL").fetchone()[0].lower() != "wal":
                raise RuntimeError("SQLite WAL mode could not be enabled")
            for pragma in [
                "synchronous=NORMAL",
                "foreign_keys=ON",
                "temp_store=MEMORY",
            ]:
                cursor.execute("PRAGMA " + pragma)
            if cursor.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise RuntimeError("SQLite foreign keys could not be enabled")
        finally:
            cursor.close()

    return engine


def verify_database(engine: Engine) -> None:
    with engine.connect() as connection:
        result = connection.exec_driver_sql("PRAGMA integrity_check").scalars().all()
        if result != ["ok"]:
            raise RuntimeError(
                "Database integrity check failed; preserve the database and restore a backup"
            )
        from sqlalchemy import inspect

        if "alembic_version" not in inspect(connection).get_table_names():
            raise RuntimeError(
                "Database is not initialized; run setup/migrations before starting the app"
            )
        if (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
            != REVISION
        ):
            raise RuntimeError(
                "Database schema is out of date; stop the worker and run setup/migrations"
            )


def migrate_database(engine: Engine) -> None:
    config = Config()
    config.set_main_option(
        "script_location", str(REPOSITORY_ROOT / "backend/migrations")
    )
    with engine.begin() as connection:
        from sqlalchemy import inspect

        if "jobs" in inspect(connection).get_table_names():
            active = connection.execute(
                text("SELECT COUNT(*) FROM jobs WHERE lease_expires_at > :now"),
                {"now": time.time()},
            ).scalar_one()
            if active:
                raise RuntimeError(
                    "Stop the worker before running migrations: active lease detected"
                )
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    verify_database(engine)
