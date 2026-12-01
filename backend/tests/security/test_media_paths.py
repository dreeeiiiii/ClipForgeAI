import _winapi
import hashlib
from pathlib import Path
from typing import Any

import pytest
from app.adapters.ffprobe import FfprobeInspector
from app.adapters.workspace import Workspace
from app.domain.media import MediaError


@pytest.mark.parametrize(
    "relative",
    [
        "../outside.mp4",
        "C:/outside.mp4",
        "\\\\host/share/file.mp4",
        "source.mp4:stream",
    ],
)
def test_probe_paths_cannot_escape_or_inject_options(
    tmp_path: Path, monkeypatch: Any, relative: str
) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("Unsafe paths must not start a process")

    monkeypatch.setattr("app.adapters.ffprobe.subprocess.Popen", forbidden)
    with pytest.raises(MediaError) as refused:
        FfprobeInspector(Workspace(tmp_path), 1, 1).inspect(
            relative, "a" * 64, 1, lambda: False
        )
    assert refused.value.code == "MEDIA_INVALID"


def test_probe_refuses_junction_read(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    payload = b"outside fixture"
    (outside / "source.mp4").write_bytes(payload)
    _winapi.CreateJunction(str(outside), str(root / "escape"))
    try:
        with pytest.raises(MediaError):
            FfprobeInspector(Workspace(root), 1, 1).inspect(
                "escape/source.mp4",
                hashlib.sha256(payload).hexdigest(),
                len(payload),
                lambda: False,
            )
        assert (outside / "source.mp4").read_bytes() == payload
    finally:
        (root / "escape").rmdir()
