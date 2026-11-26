"""Read-only Windows diagnostics. Probe failures remain unknown; models are never loaded."""

import ctypes
import json
import os
import platform
import re
import shutil
import subprocess
from ctypes import wintypes
from datetime import UTC, datetime
from typing import Any, Literal
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from app.config import Settings
from app.modules.system.models import (
    CpuInfo,
    Diagnostics,
    FfmpegInfo,
    GpuInfo,
    MemoryInfo,
    ModelInfo,
    OllamaInfo,
    ResourceSnapshot,
    StorageInfo,
)


def command(argv: list[str], timeout: float = 5) -> str:
    result = subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return result.stdout.decode("utf-8-sig", errors="replace")


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.DWORD),
        ("load", wintypes.DWORD),
        ("total_phys", ctypes.c_ulonglong),
        ("avail_phys", ctypes.c_ulonglong),
        ("total_page", ctypes.c_ulonglong),
        ("avail_page", ctypes.c_ulonglong),
        ("total_virtual", ctypes.c_ulonglong),
        ("avail_virtual", ctypes.c_ulonglong),
        ("avail_extended", ctypes.c_ulonglong),
    ]


def memory_info() -> MemoryInfo:
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("Available physical memory could not be measured")
    return MemoryInfo(
        total_bytes=status.total_phys,
        available_bytes=status.avail_phys,
        commit_limit_bytes=status.total_page,
        commit_available_bytes=status.avail_page,
    )


class Guid(ctypes.Structure):
    _fields_ = [
        ("a", wintypes.DWORD),
        ("b", wintypes.WORD),
        ("c", wintypes.WORD),
        ("d", ctypes.c_ubyte * 8),
    ]


class AdapterDescription(ctypes.Structure):
    _fields_ = [
        ("name", ctypes.c_wchar * 128),
        ("vendor", wintypes.UINT),
        ("device", wintypes.UINT),
        ("subsystem", wintypes.UINT),
        ("revision", wintypes.UINT),
        ("dedicated", ctypes.c_size_t),
        ("dedicated_system", ctypes.c_size_t),
        ("shared", ctypes.c_size_t),
        ("luid_low", wintypes.DWORD),
        ("luid_high", wintypes.LONG),
        ("flags", wintypes.UINT),
    ]


def gpu_info() -> list[GpuInfo]:
    # DXGI reports capacities, not current usage or proof of physically separate VRAM.
    from uuid import UUID

    iid = Guid.from_buffer_copy(UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le)
    factory = ctypes.c_void_p()
    create = ctypes.windll.dxgi.CreateDXGIFactory1
    create.argtypes = [ctypes.POINTER(Guid), ctypes.POINTER(ctypes.c_void_p)]
    create.restype = ctypes.c_long
    if create(ctypes.byref(iid), ctypes.byref(factory)) < 0:
        raise OSError("DXGI adapter enumeration unavailable")

    def method(ptr: ctypes.c_void_p, index: int, restype: Any, *argtypes: Any) -> Any:
        table = ctypes.cast(
            ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))
        ).contents
        return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(table[index])

    adapters: list[GpuInfo] = []
    try:
        for index in range(16):
            adapter = ctypes.c_void_p()
            hr = method(
                factory,
                12,
                ctypes.c_long,
                wintypes.UINT,
                ctypes.POINTER(ctypes.c_void_p),
            )(factory, index, ctypes.byref(adapter))
            if hr < 0:
                break
            try:
                desc = AdapterDescription()
                if (
                    method(
                        adapter, 10, ctypes.c_long, ctypes.POINTER(AdapterDescription)
                    )(adapter, ctypes.byref(desc))
                    < 0
                ):
                    continue
                integrated = (
                    desc.name.strip().lower()
                    in {"amd radeon graphics", "amd radeon(tm) graphics"}
                    or "intel(r) uhd" in desc.name.lower()
                    or "intel(r) iris" in desc.name.lower()
                )
                adapters.append(
                    GpuInfo(
                        name=desc.name,
                        memory_kind="shared (integrated model name)"
                        if integrated
                        else "unverified",
                        adapter_reported_dedicated_bytes=desc.dedicated,
                        dedicated_vram_bytes=0 if integrated else None,
                        shared_memory_bytes=desc.shared,
                        note="Integrated classification is based on the detected adapter model. Reported dedicated allocation is system-reserved memory, not separate VRAM."
                        if integrated
                        else "DXGI allocation does not establish physical VRAM; hardware acceleration is unverified.",
                    )
                )
            finally:
                method(adapter, 2, wintypes.ULONG)(adapter)
    finally:
        method(factory, 2, wintypes.ULONG)(factory)
    return adapters


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


def local_json(origin: str, endpoint: str) -> dict[str, Any]:
    opener = build_opener(ProxyHandler({}), NoRedirects())
    with opener.open(Request(origin + endpoint, method="GET"), timeout=1.5) as response:
        payload = response.read(1024 * 1024 + 1)
    if len(payload) > 1024 * 1024:
        raise ValueError("Ollama diagnostic response exceeds 1 MiB")
    data: object = json.loads(payload)
    if not isinstance(data, dict):
        raise TypeError("Ollama diagnostic response must be an object")
    return data


def ollama_info(settings: Settings, warnings: list[str]) -> OllamaInfo:
    reachable = False
    version: str | None = None
    installed: list[ModelInfo] = []
    resident: list[ModelInfo] = []
    known: dict[str, bool] = {"/api/tags": False, "/api/ps": False}
    for endpoint in ["/api/version", "/api/tags", "/api/ps"]:
        try:
            data = local_json(settings.ollama_host, endpoint)
            reachable = True
            if endpoint == "/api/version":
                version = str(data.get("version", "unknown"))[:128]
                continue
            raw = data.get("models")
            if not isinstance(raw, list) or len(raw) > 200:
                raise ValueError("Unexpected model list")
            items = [
                ModelInfo(
                    name=item.get("name", item.get("model", "unknown")),
                    size_bytes=item.get("size", 0),
                    default=item.get("name") == settings.ai_model,
                )
                for item in raw
                if isinstance(item, dict)
            ]
            if len(items) != len(raw):
                raise ValueError("Malformed model list")
            if endpoint == "/api/tags":
                installed = items
            else:
                resident = items
            known[endpoint] = True
        except (OSError, URLError, ValueError, TypeError):
            warnings.append(f"Ollama {endpoint} unavailable; state is unknown.")
    return OllamaInfo(
        reachable=reachable,
        version=version,
        models=installed,
        resident_models=resident,
        models_known=known["/api/tags"],
        residency_known=known["/api/ps"],
    )


def ffmpeg_info(warnings: list[str]) -> FfmpegInfo:
    path = shutil.which("ffmpeg")
    encoders: dict[str, Literal["available", "present_unverified", "absent"]] = {}
    info = FfmpegInfo(
        path=path,
        version=None,
        build_configuration=None,
        libass=False,
        libx264=False,
        libx265=False,
        hwaccels=[],
        encoders=encoders,
    )
    if path is None:
        warnings.append("FFmpeg not installed or not on PATH.")
        return info
    try:
        version = command([path, "-version"])
        info.version = version.splitlines()[0]
        info.build_configuration = next(
            (
                line
                for line in version.splitlines()
                if line.startswith("configuration:")
            ),
            "unknown",
        )
        info.libass = "--enable-libass" in version
        available = command([path, "-hide_banner", "-encoders"])
        names = set(re.findall(r"^\s*[VAS.][A-Z.]{5}\s+(\S+)", available, re.MULTILINE))
        # Match lines directly too; FFmpeg flag alphabets vary between builds.
        names.update(
            line.split()[1]
            for line in available.splitlines()
            if len(line.split()) >= 2 and len(line.split()[0]) == 6
        )
        for name in ["libx264", "libx265", "h264_nvenc", "h264_amf", "h264_qsv"]:
            info.encoders[name] = "present_unverified" if name in names else "absent"
        info.libx264 = "libx264" in names
        info.libx265 = "libx265" in names
        info.hwaccels = [
            line.strip()
            for line in command([path, "-hide_banner", "-hwaccels"]).splitlines()
            if line.strip() and not line.startswith("Hardware")
        ]
        if info.libx264:
            command(
                [
                    path,
                    "-v",
                    "error",
                    "-nostdin",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=s=16x16:d=0.1",
                    "-frames:v",
                    "1",
                    "-c:v",
                    "libx264",
                    "-threads",
                    "1",
                    "-f",
                    "null",
                    "-",
                ]
            )
            info.encoders["libx264"] = "available"
    except (OSError, subprocess.SubprocessError):
        warnings.append(
            "One or more FFmpeg probes failed; listed hardware encoders remain unverified."
        )
    return info


class WindowsResourceMonitor:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def resources(self) -> ResourceSnapshot:
        warnings: list[str] = []
        memory = memory_info()
        path = self.settings.data_dir
        while not path.exists() and path.parent != path:
            path = path.parent
        disk = shutil.disk_usage(path)
        return ResourceSnapshot(
            captured_at=datetime.now(UTC).isoformat(),
            memory=memory,
            storage=[
                StorageInfo(
                    path=str(self.settings.data_dir),
                    free_bytes=disk.free,
                    total_bytes=disk.total,
                )
            ],
            ollama=ollama_info(self.settings, warnings),
            warnings=warnings,
        )

    def snapshot(self) -> Diagnostics:
        resources = self.resources()
        warnings = resources.warnings
        cpu = CpuInfo(
            model=platform.processor() or "unknown",
            physical_cores=None,
            logical_threads=os.cpu_count() or 1,
            architecture=platform.machine(),
        )
        try:
            script = "[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new(); @(Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors) | ConvertTo-Json -Compress"
            raw = json.loads(
                command(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        script,
                    ],
                    timeout=8,
                )
            )
            rows = raw if isinstance(raw, list) else [raw]
            cpu.model = "; ".join(str(row["Name"]).strip() for row in rows)
            cpu.physical_cores = sum(int(row["NumberOfCores"]) for row in rows)
            cpu.logical_threads = sum(
                int(row["NumberOfLogicalProcessors"]) for row in rows
            )
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            warnings.append("CPU physical-core probe unavailable.")
        try:
            gpu = gpu_info()
        except (OSError, AttributeError):
            gpu = []
            warnings.append(
                "GPU details unavailable; shared/dedicated capacity is unknown."
            )
        ffmpeg = ffmpeg_info(warnings)
        if resources.memory.available_bytes < self.settings.system_safety_reserve_bytes:
            warnings.append(
                "Available physical memory is below the initial safety reserve (ESTIMATE); close other applications before processing."
            )
        for model in resources.ollama.models:
            if (
                model.size_bytes >= resources.memory.total_bytes
                or "qwen3-coder" in model.name
                or model.name.startswith("qwen3:8b")
            ):
                warnings.append(
                    f"{model.name} is not recommended as a default on this machine. Existing models are preserved."
                )
        profile: Literal["low-resource", "balanced", "performance"] = "low-resource"
        if resources.memory.total_bytes >= 32 * 1024**3:
            profile = "performance"
        elif resources.memory.total_bytes >= 12 * 1024**3:
            profile = "balanced"
        return Diagnostics(
            **resources.model_dump(),
            cpu=cpu,
            gpu=gpu,
            ffmpeg=ffmpeg,
            os=platform.platform(),
            recommended_profile=profile,
        )
