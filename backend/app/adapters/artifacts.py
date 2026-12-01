import re
from datetime import UTC, datetime

from sqlalchemy import RowMapping, text

from app.adapters.jobs import SqliteJobStore
from app.adapters.workspace import PathValidationError, Workspace
from app.domain.projects import ProjectNotFound
from app.domain.retention import RetentionClass, retention_class
from app.modules.artifacts.models import (
    MissingArtifact,
    RegistryArtifact,
    RegistrySource,
)

_SOURCE_ID = re.compile(r"^src_[0-9a-f]{32}$")


class SqliteArtifactRegistry:
    def __init__(self, jobs: SqliteJobStore, workspace: Workspace) -> None:
        self.jobs = jobs
        self.workspace = workspace

    @staticmethod
    def _source_id(value: object) -> str | None:
        return value if isinstance(value, str) and _SOURCE_ID.fullmatch(value) else None

    @staticmethod
    def _epoch(value: object) -> datetime:
        return datetime.fromtimestamp(float(str(value)), UTC)

    def list_project(
        self, project_id: str
    ) -> tuple[list[RegistrySource], list[RegistryArtifact]]:
        with self.jobs.engine.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM projects WHERE id=:id AND deleted_at IS NULL"),
                {"id": project_id},
            ).first()
            if exists is None:
                raise ProjectNotFound(project_id)
            source_rows = connection.execute(
                text(
                    "SELECT id,path,sha256,size_bytes,created_at FROM sources "
                    "WHERE project_id=:id ORDER BY created_at,id"
                ),
                {"id": project_id},
            ).mappings()
            artifact_rows = connection.execute(
                text(
                    "SELECT a.id,a.job_id,a.kind,a.stage,a.path,a.sha256,a.size_bytes,"
                    "a.created_at,CASE WHEN json_valid(a.metadata_json) "
                    "THEN json_extract(a.metadata_json,'$.source_id') END AS source_id "
                    "FROM artifacts a JOIN jobs j ON j.id=a.job_id "
                    "WHERE j.project_id=:id ORDER BY a.created_at,a.id"
                ),
                {"id": project_id},
            ).mappings()
            sources = [self._source(row, project_id) for row in source_rows]
            artifacts = [self._artifact(row) for row in artifact_rows]
        return sources, artifacts

    @staticmethod
    def _source(row: RowMapping, project_id: str) -> RegistrySource:
        path = str(row["path"])
        classified = retention_class(path)
        if classified is not RetentionClass.PROTECTED:
            raise RuntimeError(
                f"Source {row['id']} of project {project_id} escapes the "
                "protected sources container"
            )
        return RegistrySource(
            id=str(row["id"]),
            path=path,
            sha256=str(row["sha256"]),
            size_bytes=int(str(row["size_bytes"])),
            created_at=SqliteArtifactRegistry._epoch(row["created_at"]),
            retention_class=classified,
        )

    @staticmethod
    def _artifact(row: RowMapping) -> RegistryArtifact:
        path = str(row["path"])
        return RegistryArtifact(
            id=str(row["id"]),
            job_id=str(row["job_id"]),
            source_id=SqliteArtifactRegistry._source_id(row["source_id"]),
            kind=str(row["kind"]),
            stage=str(row["stage"]),
            path=path,
            sha256=str(row["sha256"]),
            size_bytes=int(str(row["size_bytes"])),
            created_at=SqliteArtifactRegistry._epoch(row["created_at"]),
            retention_class=retention_class(path),
        )

    def verify_missing(self) -> list[MissingArtifact]:
        with self.jobs.engine.connect() as connection:
            rows = connection.execute(
                text("SELECT id,path FROM artifacts ORDER BY id")
            ).mappings()
            entries = [(str(row["id"]), str(row["path"])) for row in rows]
        missing: list[MissingArtifact] = []
        for artifact_id, path in entries:
            try:
                target = self.workspace.resolve(path)
            except PathValidationError:
                missing.append(
                    MissingArtifact(id=artifact_id, path=path, reason="invalid_path")
                )
                continue
            if not target.is_file():
                missing.append(
                    MissingArtifact(id=artifact_id, path=path, reason="missing")
                )
        return missing
