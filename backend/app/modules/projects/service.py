from app.domain.projects import ProjectConflict
from app.modules.projects.models import ProjectPage, ProjectResponse
from app.ports.projects import ProjectRepository


class ProjectService:
    def __init__(self, repository: ProjectRepository) -> None:
        self.repository = repository

    def create(self, name: str) -> ProjectResponse:
        return ProjectResponse.model_validate(self.repository.create(name))

    def get(self, project_id: str, *, include_deleted: bool) -> ProjectResponse:
        return ProjectResponse.model_validate(
            self.repository.get(project_id, include_deleted=include_deleted)
        )

    def list(
        self, *, limit: int, cursor: str | None, include_deleted: bool
    ) -> ProjectPage:
        rows = self.repository.list(
            limit=limit + 1, cursor=cursor, include_deleted=include_deleted
        )
        return ProjectPage(
            items=[ProjectResponse.model_validate(row) for row in rows[:limit]],
            next_cursor=rows[limit - 1].id if len(rows) > limit else None,
        )

    def rename(self, project_id: str, name: str) -> ProjectResponse:
        return ProjectResponse.model_validate(self.repository.rename(project_id, name))

    def delete(self, project_id: str, *, purge: bool, confirmation: str | None) -> None:
        if purge and confirmation != project_id:
            raise ProjectConflict("Confirm purge by supplying the exact project ID.")
        self.repository.delete(project_id, purge=purge)
