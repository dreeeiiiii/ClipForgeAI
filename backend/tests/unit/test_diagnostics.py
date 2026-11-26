import subprocess
from pathlib import Path
from typing import Any

from app.adapters import diagnostics as probes
from app.config import Settings
from app.modules.system.models import MemoryInfo


def test_ollama_only_read_endpoints_and_bounded_models(monkeypatch: Any) -> None:
    endpoints: list[str] = []

    def response(origin: str, endpoint: str) -> dict[str, object]:
        endpoints.append(endpoint)
        return (
            {"version": "test"}
            if endpoint == "/api/version"
            else {"models": [{"name": "qwen3:8b", "size": 123}]}
        )

    monkeypatch.setattr(probes, "local_json", response)
    info = probes.ollama_info(Settings(_env_file=None), [])
    assert endpoints == ["/api/version", "/api/tags", "/api/ps"]
    assert info.reachable and info.residency_known and info.models_known
    assert not info.models[0].default


def test_missing_ollama_is_unknown_not_empty_success(monkeypatch: Any) -> None:
    def unavailable(*args: object) -> None:
        raise OSError("offline")

    monkeypatch.setattr(probes, "local_json", unavailable)
    warnings: list[str] = []
    info = probes.ollama_info(Settings(_env_file=None), warnings)
    assert not info.reachable and not info.models_known and not info.residency_known
    assert len(warnings) == 3


def test_ffmpeg_hardware_encoders_stay_unverified(monkeypatch: Any) -> None:
    monkeypatch.setattr(probes.shutil, "which", lambda _: "ffmpeg.exe")
    calls: list[list[str]] = []

    def output(argv: list[str], timeout: float = 5) -> str:
        calls.append(argv)
        if "-version" in argv:
            return "ffmpeg test\nconfiguration: --enable-libass"
        if "-encoders" in argv:
            return " V..... libx264 test\n V..... h264_amf test"
        if "-hwaccels" in argv:
            return "Hardware acceleration methods:\nd3d11va"
        return ""

    monkeypatch.setattr(probes, "command", output)
    info = probes.ffmpeg_info([])
    assert info.encoders["libx264"] == "available"
    assert info.encoders["h264_amf"] == "present_unverified"
    assert info.encoders["h264_nvenc"] == "absent"
    assert all("h264_amf" not in argv for argv in calls)


def test_timeouts_degrade_and_recommendation_uses_detected_ram(
    monkeypatch: Any, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        probes,
        "memory_info",
        lambda: MemoryInfo(
            total_bytes=7_000_000_000,
            available_bytes=500_000_000,
            commit_limit_bytes=10_000_000_000,
            commit_available_bytes=1_000_000_000,
        ),
    )

    def unavailable(*args: object, **kwargs: object) -> None:
        raise subprocess.TimeoutExpired("probe", 1)

    monkeypatch.setattr(probes, "command", unavailable)
    monkeypatch.setattr(probes, "gpu_info", list)
    monkeypatch.setattr(probes, "local_json", lambda *args: {"models": []})
    report = probes.WindowsResourceMonitor(
        Settings(_env_file=None, data_dir=tmp_path)
    ).snapshot()
    assert report.recommended_profile == "low-resource"
    assert report.memory.shared_gpu_usage_bytes is None
    assert any("safety reserve" in warning for warning in report.warnings)
