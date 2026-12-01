import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from app.adapters.ffmpeg_proxy import FfmpegProxyGenerator
from app.adapters.jobs import SqliteJobStore
from app.adapters.proxy import SqliteProxyStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.database import create_database
from app.domain.media import MediaError


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("timeout", "PROXY_GENERATION_TIMEOUT"),
        ("cancel", "IMPORT_CANCELLED"),
        ("disk", "DISK_LOW"),
        ("flood", "PROXY_GENERATION_FAILED"),
        ("exit", "PROXY_GENERATION_FAILED"),
    ],
)
def test_proxy_child_deadline_cancel_disk_stderr_and_reaping(
    app_settings: Settings, monkeypatch: Any, mode: str, expected: str
) -> None:
    store = SqliteProxyStore(
        SqliteJobStore(create_database(app_settings.data_dir / "clipforge.db")), 854
    )
    generator = FfmpegProxyGenerator(
        Workspace(app_settings.data_dir),
        store,
        854,
        5,
        1,
        2**63 if mode == "disk" else 0,
    )
    original = subprocess.Popen
    children = []

    def capture(argv: list[str], **kwargs: Any) -> Any:
        assert kwargs["shell"] is False and kwargs["stdin"] == subprocess.DEVNULL
        assert "FFREPORT" not in kwargs["env"]
        child = original(argv, **kwargs)
        children.append(child)
        return child

    monkeypatch.setenv("FFREPORT", "file=unsafe-report.log")
    monkeypatch.setattr("app.adapters.ffmpeg_proxy.subprocess.Popen", capture)
    driver = Path(__file__).parents[1] / "fixtures/audio_child.py"
    started = time.monotonic()
    with pytest.raises(MediaError) as failure:
        generator._run(
            [
                sys.executable,
                str(driver),
                mode if mode in {"exit", "flood"} else "sleep",
            ],
            started + (0.25 if mode == "timeout" else 5),
            lambda: mode == "cancel" and time.monotonic() - started > 0.15,
        )
    assert failure.value.code == expected
    assert children and children[0].poll() is not None
    store.jobs.engine.dispose()
