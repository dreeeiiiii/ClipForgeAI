import sys

from app.adapters.diagnostics import WindowsResourceMonitor
from app.adapters.snapshots import SqliteSnapshotStore
from app.adapters.workspace import Workspace
from app.config import Settings
from app.database import create_database, verify_database


def main() -> None:
    settings = Settings()
    workspace = Workspace(settings.data_dir)
    report = WindowsResourceMonitor(settings).snapshot()
    database = workspace.resolve("clipforge.db", write=True)
    if database.exists():
        engine = create_database(database)
        try:
            verify_database(engine)
            SqliteSnapshotStore(engine).save(report)
        finally:
            engine.dispose()
    if "--json" in sys.argv:
        print(report.model_dump_json(indent=2))
        return
    print(
        f"CPU: {report.cpu.model} ({report.cpu.physical_cores} cores / {report.cpu.logical_threads} threads)"
    )
    print(
        f"RAM: {report.memory.total_bytes / 1024**3:.2f} GiB usable; {report.memory.available_bytes / 1024**3:.2f} GiB available"
    )
    for gpu in report.gpu:
        print(
            f"GPU: {gpu.name} / {gpu.memory_kind}; separate VRAM={gpu.dedicated_vram_bytes}; shared capacity={gpu.shared_memory_bytes}"
        )
    print(f"FFmpeg: {report.ffmpeg.version or 'unavailable'}")
    print(f"Encoders: {report.ffmpeg.encoders}")
    print(
        f"Ollama: {'reachable' if report.ollama.reachable else 'unavailable'}; models: {[model.name for model in report.ollama.models]}"
    )
    print(
        f"Recommended profile: {report.recommended_profile} (provisional); no models changed"
    )
    for warning in report.warnings:
        print(f"Warning: {warning}")


if __name__ == "__main__":
    main()
