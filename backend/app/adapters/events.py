import json
from datetime import UTC, datetime

from sqlalchemy import Engine, text

from app.application.events import EventBatch, JobEvent, JobView


class SqliteEventStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def snapshot(self) -> EventBatch:
        with self.engine.connect() as connection:
            connection.exec_driver_sql("BEGIN")
            sequence = int(
                connection.execute(
                    text("SELECT COALESCE(MAX(sequence),0) FROM job_events")
                ).scalar_one()
            )
            rows = (
                connection.execute(
                    text(
                        "SELECT id,project_id,status,stage_index,checkpoint_stage,progress_pct FROM jobs ORDER BY updated_at DESC,id LIMIT 100"
                    )
                )
                .mappings()
                .all()
            )
            return EventBatch(
                sequence=sequence,
                jobs=[JobView.model_validate(dict(row)) for row in rows],
            )

    def after(self, sequence: int) -> list[JobEvent]:
        with self.engine.connect() as connection:
            rows = (
                connection.execute(
                    text(
                        "SELECT sequence,job_id,type,payload,created_at FROM job_events WHERE sequence>:sequence ORDER BY sequence LIMIT 100"
                    ),
                    {"sequence": sequence},
                )
                .mappings()
                .all()
            )
        result: list[JobEvent] = []
        for row in rows:
            payload = json.loads(row["payload"])
            payload.update(
                job_id=row["job_id"],
                at=datetime.fromtimestamp(row["created_at"], UTC).isoformat(),
            )
            result.append(
                JobEvent(sequence=row["sequence"], type=row["type"], payload=payload)
            )
        return result
