"""Project metadata transactions. Deletion never removes media from disk."""

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import TypeVar
from uuid import uuid4

from sqlalchemy import Connection, Engine, RowMapping, text
from sqlalchemy.exc import OperationalError

from app.domain.projects import Project, ProjectConflict, ProjectNotFound

T = TypeVar("T")


def project_from_row(row: RowMapping) -> Project:
    return Project(
        id=str(row["id"]),
        name=str(row["name"]),
        status=str(row["status"]),
        settings=json.loads(row["settings"]),
        created_at=datetime.fromtimestamp(row["created_at"], UTC),
        updated_at=datetime.fromtimestamp(row["updated_at"], UTC),
        deleted_at=datetime.fromtimestamp(row["deleted_at"], UTC)
        if row["deleted_at"] is not None
        else None,
    )


class SqliteProjectRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def _write(self, operation: Callable[[Connection], T]) -> T:
        for attempt in range(3):
            try:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql("BEGIN IMMEDIATE")
                    return operation(connection)
            except OperationalError as error:
                if "locked" not in str(error).lower() or attempt == 2:
                    raise
                time.sleep(0.05 * 2**attempt)
        raise RuntimeError("Unreachable retry state")

    @staticmethod
    def _get(
        connection: Connection, project_id: str, *, include_deleted: bool = False
    ) -> Project:
        row = (
            connection.execute(
                text("SELECT * FROM projects WHERE id=:id"), {"id": project_id}
            )
            .mappings()
            .first()
        )
        if row is None or (row["deleted_at"] is not None and not include_deleted):
            raise ProjectNotFound(project_id)
        return project_from_row(row)

    def create(self, name: str) -> Project:
        project_id = f"prj_{time.time_ns():020d}_{uuid4().hex}"

        def operation(connection: Connection) -> Project:
            connection.execute(
                text(
                    "INSERT INTO projects(id,name,settings,created_at,updated_at) "
                    "VALUES(:id,:name,'{}',:now,:now)"
                ),
                {"id": project_id, "name": name, "now": time.time()},
            )
            return self._get(connection, project_id)

        return self._write(operation)

    def get(self, project_id: str, *, include_deleted: bool = False) -> Project:
        with self.engine.connect() as connection:
            return self._get(connection, project_id, include_deleted=include_deleted)

    def list(
        self, *, limit: int, cursor: str | None, include_deleted: bool
    ) -> list[Project]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT * FROM projects WHERE (:deleted OR deleted_at IS NULL) "
                    "AND (:cursor IS NULL OR id > :cursor) ORDER BY id LIMIT :limit"
                ),
                {"deleted": include_deleted, "cursor": cursor, "limit": limit},
            ).mappings()
            return [project_from_row(row) for row in rows]

    def rename(self, project_id: str, name: str) -> Project:
        def operation(connection: Connection) -> Project:
            self._get(connection, project_id)
            connection.execute(
                text("UPDATE projects SET name=:name,updated_at=:now WHERE id=:id"),
                {"id": project_id, "name": name, "now": time.time()},
            )
            return self._get(connection, project_id)

        return self._write(operation)

    def delete(self, project_id: str, *, purge: bool) -> None:
        def operation(connection: Connection) -> None:
            project = self._get(connection, project_id, include_deleted=True)
            if not purge and project.deleted_at is not None:
                return
            pending = connection.execute(
                text(
                    "SELECT COUNT(*) FROM jobs WHERE project_id=:id AND "
                    "(status NOT IN ('completed','failed','cancelled') "
                    "OR lease_expires_at > :now)"
                ),
                {"id": project_id, "now": time.time()},
            ).scalar_one()
            if pending:
                raise ProjectConflict("Cancel or finish project jobs before deletion.")
            if purge:
                if project.deleted_at is None:
                    raise ProjectConflict("Soft delete the project before purging.")
                for table in ("artifacts", "job_events"):
                    connection.execute(
                        text(
                            f"DELETE FROM {table} WHERE job_id IN "
                            "(SELECT id FROM jobs WHERE project_id=:id)"
                        ),
                        {"id": project_id},
                    )
                connection.execute(
                    text("DELETE FROM sources WHERE project_id=:id"), {"id": project_id}
                )
                connection.execute(
                    text("DELETE FROM jobs WHERE project_id=:id"), {"id": project_id}
                )
                connection.execute(
                    text("DELETE FROM projects WHERE id=:id"), {"id": project_id}
                )
            else:
                connection.execute(
                    text(
                        "UPDATE projects SET deleted_at=:now,updated_at=:now WHERE id=:id"
                    ),
                    {"id": project_id, "now": time.time()},
                )

        self._write(operation)
