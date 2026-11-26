from pydantic import BaseModel


class JobEvent(BaseModel):
    sequence: int
    type: str
    payload: dict[str, object]


class JobView(BaseModel):
    id: str
    project_id: str
    status: str
    stage_index: int
    checkpoint_stage: int
    progress_pct: float


class EventBatch(BaseModel):
    sequence: int
    jobs: list[JobView]
