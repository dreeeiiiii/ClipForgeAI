from collections.abc import Callable
from typing import Protocol

from app.domain.jobs import Job
from app.domain.media import SourceRecord


class SourceInspectionStore(Protocol):
    def get_source(self, source_id: str) -> SourceRecord: ...
    def enqueue_inspection(self, source_id: str) -> Job: ...
    def persist_metadata(
        self, source_id: str, job: Job, metadata: dict[str, object]
    ) -> None: ...


class MediaInspector(Protocol):
    def inspect(
        self,
        relative_path: str,
        sha256: str,
        size_bytes: int,
        cancelled: Callable[[], bool],
    ) -> dict[str, object]: ...
