import _winapi
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from app.adapters.audio import SqliteAudioStore
from app.adapters.ffmpeg_audio import FfmpegAudioExtractor
from app.adapters.jobs import SqliteJobStore
from app.adapters.media import SqliteSourceInspectionStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.domain.media import MediaError
from fastapi.testclient import TestClient

from backend.tests.contract.test_audio_extraction import inspected
from backend.tests.contract.test_source_inspection import client

__all__ = ["client"]


@pytest.mark.parametrize(
    "path",
    [
        "../outside.mp4",
        "C:/outside.mp4",
        "\\\\host/share/file.mp4",
        "source.mp4:stream",
        "-i.mp4",
    ],
)
def test_audio_source_paths_are_server_generated(
    client: TestClient,
    app_settings: Settings,
    tmp_path: Path,
    monkeypatch: Any,
    path: str,
) -> None:
    receipt = inspected(client, app_settings, tmp_path)
    jobs = SqliteJobStore(client.app.state.services.database)
    store = SqliteAudioStore(jobs)
    queued = store.enqueue(receipt["id"])
    source = SqliteSourceInspectionStore(jobs).get_source(receipt["id"])

    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("An unsafe source path must never start FFmpeg")

    monkeypatch.setattr(FfmpegAudioExtractor, "_run", forbidden)
    with pytest.raises(MediaError) as failure:
        FfmpegAudioExtractor(Workspace(app_settings.data_dir), store, 15, 1, 0).extract(
            replace(source, path=path), queued, lambda: False
        )
    assert failure.value.code == "MEDIA_INVALID"
    assert not list((app_settings.data_dir / "tmp").iterdir())


def test_audio_publication_refuses_derived_junction(
    client: TestClient, app_settings: Settings, tmp_path: Path
) -> None:
    receipt = inspected(client, app_settings, tmp_path)
    jobs = SqliteJobStore(client.app.state.services.database)
    store = SqliteAudioStore(jobs)
    job = store.enqueue(receipt["id"])
    source = SqliteSourceInspectionStore(jobs).get_source(receipt["id"])
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "preserve.txt"
    sentinel.write_text("preserve", encoding="utf-8")
    derived = app_settings.data_dir / f"projects/{source.project_id}/derived"
    derived.rmdir()
    _winapi.CreateJunction(str(outside), str(derived))
    try:
        with pytest.raises(MediaError):
            FfmpegAudioExtractor(
                Workspace(app_settings.data_dir), store, 15, 1, 0
            ).extract(source, job, lambda: False)
        assert list(outside.iterdir()) == [sentinel]
        assert sentinel.read_text(encoding="utf-8") == "preserve"
        assert not list((app_settings.data_dir / "tmp").iterdir())
    finally:
        derived.rmdir()
