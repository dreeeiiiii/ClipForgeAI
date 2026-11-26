from app.adapters.workspace import Workspace
from app.config import Settings
from app.database import create_database, migrate_database


def initialize(settings: Settings) -> None:
    workspace = Workspace(settings.data_dir)
    workspace.initialize()
    engine = create_database(workspace.resolve("clipforge.db", write=True))
    try:
        migrate_database(engine)
    finally:
        engine.dispose()


if __name__ == "__main__":
    initialize(Settings())
    print("ClipForge database schema verified.")
