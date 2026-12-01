from app.domain.retention import RetentionClass
from app.modules.artifacts.models import (
    ArtifactRegistryResponse,
    RegistryArtifact,
    RegistrySource,
    RetentionTotal,
)
from app.ports.artifacts import ArtifactRegistry


def _totals(
    sources: list[RegistrySource], artifacts: list[RegistryArtifact]
) -> list[RetentionTotal]:
    counts = {retention_class: [0, 0] for retention_class in RetentionClass}
    for source in sources:
        counts[source.retention_class][0] += 1
        counts[source.retention_class][1] += source.size_bytes
    for artifact in artifacts:
        if artifact.retention_class is None:
            continue
        counts[artifact.retention_class][0] += 1
        counts[artifact.retention_class][1] += artifact.size_bytes
    return [
        RetentionTotal(
            retention_class=retention_class,
            count=count,
            size_bytes=size_bytes,
        )
        for retention_class, (count, size_bytes) in counts.items()
    ]


class ArtifactService:
    def __init__(self, registry: ArtifactRegistry, artifact_ttl_days: int) -> None:
        self.registry = registry
        self.artifact_ttl_days = artifact_ttl_days

    def project_registry(self, project_id: str) -> ArtifactRegistryResponse:
        sources, artifacts = self.registry.list_project(project_id)
        return ArtifactRegistryResponse(
            project_id=project_id,
            artifact_ttl_days=self.artifact_ttl_days,
            sources=sources,
            artifacts=artifacts,
            totals=_totals(sources, artifacts),
        )
