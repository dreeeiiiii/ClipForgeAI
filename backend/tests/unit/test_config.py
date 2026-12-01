from pathlib import Path

import pytest
from app.config import REPOSITORY_ROOT, Settings
from pydantic import ValidationError


def test_environment_template_and_relative_storage() -> None:
    config = Settings(_env_file=REPOSITORY_ROOT / ".env.example")
    assert config.data_dir == REPOSITORY_ROOT / "data"
    assert config.ai_model == "qwen3:1.7b"
    assert config.ffmpeg_threads == 4
    assert config.artifact_ttl_days == 30


@pytest.mark.parametrize(
    "overrides",
    [
        {"host": "0.0.0.0"},
        {"ai_model": "qwen3:8b"},
        {"ai_model": "qwen3-coder:latest"},
        {"port": 0},
        {"port": 65536},
        {"ollama_host": "http://evil.example"},
        {"ollama_host": "http://localhost@evil.example"},
        {"ollama_host": "http://localhost/api"},
        {"ollama_host": "http://localhost:99999"},
        {"system_safety_reserve_bytes": -1},
        {"max_upload_bytes": 0},
        {"disk_floor_bytes": -1},
        {"ffmpeg_threads": 999},
        {"whisper_compute": "float32"},
        {"preview_height": 853},
        {"artifact_ttl_days": 0},
        {"artifact_ttl_days": 3651},
    ],
)
def test_invalid_settings_fail_fast(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **overrides)


def test_unknown_dotenv_keys_rejected(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("TYPO_SETTING=1", encoding="utf-8")
    with pytest.raises(ValidationError, match="Extra inputs"):
        Settings(_env_file=env)
