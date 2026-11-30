import unicodedata
from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    field_validator,
)

ProjectId = Annotated[str, StringConstraints(pattern=r"^prj_[A-Za-z0-9_-]{1,80}$")]


class ProjectName(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200, strict=True)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if any(unicodedata.category(char).startswith("C") for char in value):
            raise ValueError("Project names cannot contain control characters")
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be blank")
        return value


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    status: str
    settings: dict[str, JsonValue]
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class ProjectPage(BaseModel):
    items: list[ProjectResponse]
    next_cursor: str | None
