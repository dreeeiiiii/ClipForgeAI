"""One foreground supervisor for API + worker; Vite is development-only."""

import os
import signal
import subprocess
import sys
from threading import Event

from app.adapters.workspace import Workspace
from app.config import REPOSITORY_ROOT, Settings
from app.database import create_database, verify_database


def commands(settings: Settings) -> list[list[str]]:
    return [
        [sys.executable, "-m", "worker.runner"],
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:create_app",
            "--factory",
            "--host",
            settings.host,
            "--port",
            str(settings.port),
            "--no-access-log",
        ],
    ]


def supervise(settings: Settings, stop: Event) -> None:
    if not (REPOSITORY_ROOT / "frontend/dist/index.html").is_file():
        raise RuntimeError("Frontend build missing; run scripts/setup.ps1 first")
    workspace = Workspace(settings.data_dir)
    engine = create_database(workspace.resolve("clipforge.db", write=True))
    try:
        verify_database(engine)
    finally:
        engine.dispose()
    environment = dict(os.environ)
    environment.update(
        {key: str(value) for key, value in settings.model_dump(by_alias=True).items()}
    )
    children: list[subprocess.Popen[bytes]] = []
    try:
        for argv in commands(settings):
            children.append(
                subprocess.Popen(
                    argv,
                    cwd=REPOSITORY_ROOT / "backend",
                    env=environment,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
                )
            )
        print(
            f"ClipForge: http://127.0.0.1:{settings.port} (Ctrl+C to stop)", flush=True
        )
        while not stop.wait(0.25):
            if any(child.poll() is not None for child in children):
                raise RuntimeError(
                    "API or worker exited; inspect the output above before restarting"
                )
    finally:
        for child in children:
            if child.poll() is None:
                try:
                    child.send_signal(signal.CTRL_BREAK_EVENT)
                except OSError:
                    child.terminate()
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)


def main() -> None:
    stop = Event()

    def shutdown(signum: int, frame: object) -> None:
        stop.set()

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, shutdown)
    supervise(Settings(), stop)


if __name__ == "__main__":
    main()
