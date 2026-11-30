from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.modules.projects.models import (
    ProjectId,
    ProjectName,
    ProjectPage,
    ProjectResponse,
)
from app.modules.projects.service import ProjectService


def project_router(get_service: Callable[[], ProjectService]) -> APIRouter:
    router = APIRouter(prefix="/api/v1/projects", tags=["projects"])
    dependency = Depends(get_service)

    @router.post("", response_model=ProjectResponse, status_code=201)
    def create(
        body: ProjectName, service: ProjectService = dependency
    ) -> ProjectResponse:
        return service.create(body.name)

    @router.get("", response_model=ProjectPage)
    def list_projects(
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        cursor: Annotated[ProjectId | None, Query(max_length=84)] = None,
        include_deleted: bool = False,
        service: ProjectService = dependency,
    ) -> ProjectPage:
        return service.list(limit=limit, cursor=cursor, include_deleted=include_deleted)

    @router.get("/{project_id}", response_model=ProjectResponse)
    def get(
        project_id: ProjectId,
        include_deleted: bool = False,
        service: ProjectService = dependency,
    ) -> ProjectResponse:
        return service.get(project_id, include_deleted=include_deleted)

    @router.patch("/{project_id}", response_model=ProjectResponse)
    def rename(
        project_id: ProjectId, body: ProjectName, service: ProjectService = dependency
    ) -> ProjectResponse:
        return service.rename(project_id, body.name)

    @router.delete("/{project_id}", status_code=204)
    def delete(
        project_id: ProjectId,
        purge: bool = False,
        confirmation: Annotated[ProjectId | None, Query(max_length=84)] = None,
        service: ProjectService = dependency,
    ) -> Response:
        service.delete(project_id, purge=purge, confirmation=confirmation)
        return Response(status_code=204)

    return router
