from pathlib import Path

import pytest
from app.config import Settings
from app.database import create_database, migrate_database


@pytest.fixture
def app_settings(tmp_path: Path) -> Settings:
    engine = create_database(tmp_path / "clipforge.db")
    migrate_database(engine)
    engine.dispose()
    return Settings(_env_file=None, data_dir=tmp_path)
