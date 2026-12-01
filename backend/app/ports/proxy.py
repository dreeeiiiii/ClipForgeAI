from collections.abc import Callable
from typing import Protocol

from app.domain.jobs import Job
from app.domain.media import SourceRecord
from app.modules.ingest.proxy_models import ProxyArtifact


class ProxyStore(Protocol):
    """Preview proxy stage persistence boundary."""

    def enqueue(self, source_id: str) -> Job:
        raise NotImplementedError

    def cached(self, source: SourceRecord, cache_key: str) -> ProxyArtifact | None:
        raise NotImplementedError

    def publish(self, job: Job, artifact: ProxyArtifact) -> None:
        raise NotImplementedError

    def result(self, source_id: str) -> ProxyArtifact:
        raise NotImplementedError


class ProxyGenerator(Protocol):
    def generate(
        self, source: SourceRecord, job: Job, cancelled: Callable[[], bool]
    ) -> ProxyArtifact:
        raise NotImplementedError
