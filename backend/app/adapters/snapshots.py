import time
from uuid import uuid4

from sqlalchemy import Engine, text

from app.modules.system.models import Diagnostics


class SqliteSnapshotStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def save(self, snapshot: Diagnostics) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO system_snapshots(id,recommended_profile,payload,captured_at) VALUES(:id,:profile,:payload,:at)"
                ),
                {
                    "id": "sys_" + uuid4().hex,
                    "profile": snapshot.recommended_profile,
                    "payload": snapshot.model_dump_json(),
                    "at": time.time(),
                },
            )

    def queued_jobs(self) -> int:
        with self.engine.connect() as connection:
            return int(
                connection.execute(
                    text("SELECT COUNT(*) FROM jobs WHERE status='queued'")
                ).scalar_one()
            )
