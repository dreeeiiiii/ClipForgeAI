from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class UploadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    project_id: str
    kind: Literal["upload"]
    original_ref: str
    path: str
    sha256: str
    size_bytes: int
    media_type: str
    ingest_status: Literal["uploaded"]
    created_at: datetime
