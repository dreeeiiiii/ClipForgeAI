"""Run the P3-01 adapter against a registered audio artifact under the worker lock."""

import argparse

from app.adapters.audio import SqliteAudioStore
from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.database import create_database, verify_database

from worker.runner import worker_lock
from worker.whisper_adapter import transcribe_audio


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_id")
    args = parser.parse_args()
    settings = Settings()
    workspace = Workspace(settings.data_dir)
    with worker_lock(workspace.resolve("worker.lock", write=True)):
        engine = create_database(workspace.resolve("clipforge.db"))
        try:
            verify_database(engine)
            store = SqliteJobStore(engine)
            source = SqliteSourceInspectionStore(store).get_source(args.source_id)
            artifact = SqliteAudioStore(store).result(source.id)
            transcribe_audio(
                settings,
                source.project_id,
                artifact,
                lambda segment: print(segment.model_dump_json(), flush=True),
                lambda: False,
            )
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
