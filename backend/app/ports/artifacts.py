from typing import Protocol

from app.modules.artifacts.models import (
    MissingArtifact,
    RegistryArtifact,
    RegistrySource,
)


class ArtifactRegistry(Protocol):
    """Registered source/derived inventory and existence verification."""

    def list_project(
        self, project_id: str
    ) -> tuple[list[RegistrySource], list[RegistryArtifact]]: ...

    def verify_missing(self) -> list[MissingArtifact]: ...
