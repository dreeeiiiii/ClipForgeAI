from collections.abc import Callable
from typing import Protocol

from app.domain.jobs import Job
from app.domain.media import SourceRecord
from app.modules.ingest.audio_models import AudioArtifact


class AudioStore(Protocol):
    """Audio stage persistence boundary."""

    def enqueue(self, source_id: str) -> Job:
        raise NotImplementedError

    def cached(self, source: SourceRecord, cache_key: str) -> AudioArtifact | None:
        raise NotImplementedError

    def publish(self, job: Job, artifact: AudioArtifact) -> None:
        raise NotImplementedError

    def result(self, source_id: str) -> AudioArtifact:
        raise NotImplementedError


class AudioExtractor(Protocol):
    def extract(
        self, source: SourceRecord, job: Job, cancelled: Callable[[], bool]
    ) -> AudioArtifact:
        raise NotImplementedError
