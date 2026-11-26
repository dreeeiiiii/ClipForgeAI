from typing import Protocol

from app.modules.system.models import Diagnostics, ResourceSnapshot


class ResourceMonitor(Protocol):
    def snapshot(self) -> Diagnostics: ...
    def resources(self) -> ResourceSnapshot: ...


class SnapshotStore(Protocol):
    def save(self, snapshot: Diagnostics) -> None: ...
    def queued_jobs(self) -> int: ...


class SystemService:
    def __init__(self, monitor: ResourceMonitor, snapshots: SnapshotStore) -> None:
        self.monitor = monitor
        self.snapshots = snapshots

    def diagnostics(self) -> Diagnostics:
        snapshot = self.monitor.snapshot()
        snapshot.queued_jobs = self.snapshots.queued_jobs()
        self.snapshots.save(snapshot)
        return snapshot

    def resources(self) -> ResourceSnapshot:
        snapshot = self.monitor.resources()
        snapshot.queued_jobs = self.snapshots.queued_jobs()
        return snapshot
