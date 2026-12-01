from dataclasses import dataclass, field
from enum import StrEnum


class JobStatus(StrEnum):
    QUEUED = "queued"
    PREFLIGHT = "preflight"
    WAITING_MEMORY = "waiting_memory"
    RUNNING = "running"
    CHECKPOINTING = "checkpointing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.QUEUED: frozenset({JobStatus.PREFLIGHT, JobStatus.CANCELLED}),
    JobStatus.PREFLIGHT: frozenset(
        {
            JobStatus.RUNNING,
            JobStatus.WAITING_MEMORY,
            JobStatus.FAILED,
            JobStatus.CANCELLED,
        }
    ),
    JobStatus.WAITING_MEMORY: frozenset({JobStatus.PREFLIGHT, JobStatus.CANCELLED}),
    JobStatus.RUNNING: frozenset(
        {JobStatus.CHECKPOINTING, JobStatus.FAILED, JobStatus.CANCELLED}
    ),
    JobStatus.CHECKPOINTING: frozenset(
        {
            JobStatus.PREFLIGHT,
            JobStatus.COMPLETED,
            JobStatus.FAILED,
            JobStatus.CANCELLED,
        }
    ),
    JobStatus.FAILED: frozenset({JobStatus.QUEUED}),
    JobStatus.CANCELLED: frozenset({JobStatus.QUEUED}),
    JobStatus.COMPLETED: frozenset(),
}
ACTIVE = frozenset(
    {
        JobStatus.PREFLIGHT,
        JobStatus.RUNNING,
        JobStatus.CHECKPOINTING,
        JobStatus.WAITING_MEMORY,
    }
)


class InvalidTransition(ValueError):
    pass


def validate_transition(
    current: JobStatus, target: JobStatus, *, recovering: bool = False
) -> None:
    if recovering and current in ACTIVE and target == JobStatus.QUEUED:
        return
    if target not in TRANSITIONS[current]:
        raise InvalidTransition(f"Illegal job transition: {current} -> {target}")


@dataclass(frozen=True)
class Job:
    id: str
    project_id: str
    type: str
    status: JobStatus
    checkpoint_stage: int
    worker_id: str | None
    lease_expires_at: float | None
    cancel_requested: bool
    input: dict[str, object] = field(default_factory=dict)
