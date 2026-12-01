import hashlib
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from app.adapters.ffprobe import FfprobeInspector
from app.adapters.workspace import Workspace
from app.domain.media import MediaError

from backend.tests.fixtures.media import generate_video


@pytest.mark.parametrize("audio", [True, False])
def test_real_ffprobe_on_generated_video_preserves_bytes(
    tmp_path: Path, audio: bool
) -> None:
    source = generate_video(tmp_path, audio=audio)
    before = hashlib.file_digest(source.open("rb"), "sha256").hexdigest()
    inspector = FfprobeInspector(Workspace(tmp_path), 15, 1)
    metadata = inspector.inspect(
        source.name, before, source.stat().st_size, lambda: False
    )
    assert (
        metadata["width"] == 64
        and metadata["height"] == 48
        and metadata["video_codec"] == "h264"
    )
    assert 390 <= metadata["duration_ms"] <= 450
    assert metadata["fps"] == pytest.approx(30000 / 1001)
    assert len(metadata["audio"]) == (1 if audio else 0)
    if audio:
        assert metadata["audio"][0]["codec"] == "aac"
        assert metadata["audio"][0]["channel_layout"] == "stereo"
    assert hashlib.file_digest(source.open("rb"), "sha256").hexdigest() == before


def test_real_probe_refuses_playlist_network_and_invalid_file(tmp_path: Path) -> None:
    source = tmp_path / "hostile.mp4"
    original = (
        b"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nhttp://127.0.0.1:1/private\n"
    )
    source.write_bytes(original)
    inspector = FfprobeInspector(Workspace(tmp_path), 5, 1)
    with pytest.raises(MediaError) as refused:
        inspector.inspect(
            source.name,
            hashlib.sha256(original).hexdigest(),
            len(original),
            lambda: False,
        )
    assert refused.value.code == "MEDIA_INVALID"
    assert source.read_bytes() == original


def test_missing_tool_and_changed_source_fail_before_probe(
    tmp_path: Path, monkeypatch: Any
) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fixture")
    inspector = FfprobeInspector(Workspace(tmp_path), 5, 1)
    monkeypatch.setattr("app.adapters.ffprobe.shutil.which", lambda _: None)
    with pytest.raises(MediaError) as missing:
        inspector.inspect(
            source.name, hashlib.sha256(b"fixture").hexdigest(), 7, lambda: False
        )
    assert missing.value.code == "FFPROBE_UNAVAILABLE"
    with pytest.raises(MediaError) as changed:
        inspector.inspect(source.name, "a" * 64, 7, lambda: False)
    assert changed.value.code == "SOURCE_CHANGED"


@pytest.mark.parametrize(
    "mode,expected",
    [("flood", "MEDIA_PROBE_OUTPUT_LIMIT"), ("sleep", "MEDIA_PROBE_TIMEOUT")],
)
def test_probe_output_cap_timeout_and_process_cleanup(
    tmp_path: Path, monkeypatch: Any, mode: str, expected: str
) -> None:
    real_popen = subprocess.Popen
    children = []

    def controlled(argv: list[str], **kwargs: Any) -> Any:
        assert kwargs["shell"] is False and kwargs["stdin"] == subprocess.DEVNULL
        child = real_popen(argv, **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr("app.adapters.ffprobe.subprocess.Popen", controlled)
    inspector = FfprobeInspector(Workspace(tmp_path), 1, 1)
    driver = Path(__file__).parents[1] / "fixtures/probe_child.py"
    with pytest.raises(MediaError) as refused:
        inspector._run(
            [sys.executable, str(driver), mode], time.monotonic() + 0.2, lambda: False
        )
    assert refused.value.code == expected
    assert children and children[0].poll() is not None


def test_active_probe_cancellation_reaps_child(tmp_path: Path) -> None:
    inspector = FfprobeInspector(Workspace(tmp_path), 5, 1)
    driver = Path(__file__).parents[1] / "fixtures/probe_child.py"
    started = time.monotonic()
    with pytest.raises(MediaError) as refused:
        inspector._run(
            [sys.executable, str(driver), "sleep"],
            started + 5,
            lambda: time.monotonic() - started > 0.1,
        )
    assert refused.value.code == "IMPORT_CANCELLED"


def test_real_matroska_container_is_supported(tmp_path: Path) -> None:
    original = generate_video(tmp_path)
    source = tmp_path / "generated.mkv"
    executable = shutil.which("ffmpeg")
    assert executable is not None
    subprocess.run(
        [
            executable,
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(original),
            "-c",
            "copy",
            str(source),
        ],
        check=True,
        capture_output=True,
        timeout=15,
    )
    metadata = FfprobeInspector(Workspace(tmp_path), 15, 1).inspect(
        source.name,
        hashlib.file_digest(source.open("rb"), "sha256").hexdigest(),
        source.stat().st_size,
        lambda: False,
    )
    assert "matroska" in metadata["format_name"] and metadata["width"] == 64
