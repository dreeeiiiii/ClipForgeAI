from collections.abc import Callable

from fastapi import APIRouter, Depends

from app.modules.artifacts.models import ArtifactRegistryResponse
from app.modules.artifacts.service import ArtifactService
from app.modules.projects.models import ProjectId


def artifact_router(get_service: Callable[[], ArtifactService]) -> APIRouter:
    router = APIRouter(prefix="/api/v1/projects", tags=["artifacts"])
    dependency = Depends(get_service)

    @router.get("/{project_id}/artifacts", response_model=ArtifactRegistryResponse)
    def project_artifacts(
        project_id: ProjectId, service: ArtifactService = dependency
    ) -> ArtifactRegistryResponse:
        return service.project_registry(project_id)

    return router
