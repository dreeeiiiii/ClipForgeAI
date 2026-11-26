from app.config import Settings
from app.database import create_database, migrate_database


def initialize(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = create_database(settings.data_dir / "clipforge.db")
    try:
        migrate_database(engine)
    finally:
        engine.dispose()


if __name__ == "__main__":
    initialize(Settings())
    print("ClipForge database schema verified.")
