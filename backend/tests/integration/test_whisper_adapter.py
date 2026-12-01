import hashlib
import os
import wave
from multiprocessing.connection import Connection
from pathlib import Path

import pytest
from app.adapters.diagnostics import WindowsResourceMonitor
from app.config import Settings
from app.modules.ingest.audio_models import AudioArtifact
from worker import whisper_adapter


@pytest.mark.skipif(
    os.environ.get("CLIPFORGE_TEST_LOCAL_WHISPER") != "1",
    reason="requires approved local weights and live resource headroom",
)
def test_local_base_cpu_inference(tmp_path: Path) -> None:
    from worker.runner import worker_lock

    installed = Settings()
    settings = installed.model_copy(update={"data_dir": tmp_path})
    model_dir = tmp_path / "models/faster-whisper-base"
    model_dir.mkdir(parents=True)
    for name in ("model.bin", "tokenizer.json", "config.json", "vocabulary.txt"):
        os.link(
            installed.data_dir / "models/faster-whisper-base" / name, model_dir / name
        )
    ident = "art_" + "1" * 32
    relative = f"projects/prj_smoke/derived/audio_{ident}.wav"
    sample = tmp_path / relative
    sample.parent.mkdir(parents=True)
    with wave.open(str(sample), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(bytes(32000))
    artifact = AudioArtifact(
        id=ident,
        source_id="src_" + "1" * 32,
        job_id="job_" + "2" * 32,
        source_sha256="a" * 64,
        sha256=hashlib.sha256(sample.read_bytes()).hexdigest(),
        cache_key="b" * 64,
        profile="fixture",
        duration_ms=1000,
        size_bytes=sample.stat().st_size,
        path=relative,
    )
    segments: list[whisper_adapter.InferenceSegment] = []
    with worker_lock(installed.data_dir / "worker.lock"):
        whisper_adapter.transcribe_audio(
            settings, "prj_smoke", artifact, segments.append, lambda: False
        )
    assert all(item.end >= item.start >= 0 for item in segments)


def report_child(audio: Path, model: Path, threads: int, pipe: Connection) -> None:
    with pipe:
        pipe.send_bytes(
            whisper_adapter.InferenceSegment(
                start=0, end=1, text=f"{os.getpid()} {threads}"
            )
            .model_dump_json()
            .encode()
        )
        pipe.send_bytes(b"null")


def test_worker_preflight_and_spawn(
    app_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    ident = "art_" + "a" * 32
    path = f"projects/prj_demo/derived/audio_{ident}.wav"
    sample = app_settings.data_dir / path
    sample.parent.mkdir(parents=True)
    sample.write_bytes(b"fixture")
    artifact = AudioArtifact(
        id=ident,
        source_id="src_" + "a" * 32,
        job_id="job_" + "b" * 32,
        source_sha256="a" * 64,
        sha256=hashlib.sha256(b"fixture").hexdigest(),
        cache_key="b" * 64,
        profile="fixture",
        duration_ms=1000,
        size_bytes=7,
        path=path,
    )
    results: list[whisper_adapter.InferenceSegment] = []

    def run() -> None:
        whisper_adapter.transcribe_audio(
            app_settings, "prj_demo", artifact, results.append, lambda: False
        )

    with pytest.raises(FileNotFoundError):
        run()
    directory = app_settings.data_dir / "models/faster-whisper-base"
    directory.mkdir(parents=True)
    for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt"):
        (directory / name).touch()
    snapshot = WindowsResourceMonitor(app_settings).resources()
    snapshot.ollama.residency_known = False
    snapshot.ollama.resident_models = []
    monkeypatch.setattr(WindowsResourceMonitor, "resources", lambda self: snapshot)
    with pytest.raises(RuntimeError, match="preflight"):
        run()
    snapshot.ollama.residency_known = True
    snapshot.memory.available_bytes = snapshot.memory.commit_available_bytes = (
        app_settings.system_safety_reserve_bytes + 512 * 1024**2
    )
    monkeypatch.setattr(whisper_adapter, "_infer", report_child)
    run()
    pid, threads = map(int, results[0].text.split())
    assert pid != os.getpid() and threads == 1
    sample.write_bytes(b"changed")
    with pytest.raises(ValueError, match="hash"):
        run()
