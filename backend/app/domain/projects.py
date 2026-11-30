from dataclasses import dataclass
from datetime import datetime


class ProjectNotFound(ValueError):
    pass


class ProjectConflict(ValueError):
    pass


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    status: str
    settings: dict[str, object]
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
