from typing import Protocol

from app.application.events import EventBatch, JobEvent


class EventStore(Protocol):
    def snapshot(self) -> EventBatch: ...
    def after(self, sequence: int) -> list[JobEvent]: ...
