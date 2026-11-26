from typing import Protocol

from app.domain.jobs import Job, JobStatus


class JobStore(Protocol):
    def claim(self, worker_id: str, *, ttl: float = 30) -> Job | None: ...
    def get(self, job_id: str) -> Job: ...
    def heartbeat(self, job_id: str, worker_id: str, *, ttl: float = 30) -> bool: ...
    def transition(
        self,
        job_id: str,
        target: JobStatus,
        *,
        actor: str,
        worker_id: str | None = None,
        reason: str = "",
    ) -> Job: ...
    def reconcile(self) -> int: ...
