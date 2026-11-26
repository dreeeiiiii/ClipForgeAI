from app.config import Settings
from app.launcher import commands


def test_daily_commands_are_loopback_api_worker_without_vite() -> None:
    argv = commands(Settings(_env_file=None, port=8123))
    assert len(argv) == 2
    assert argv[0][-1] == "worker.runner"
    assert argv[1][-3:] == ["--port", "8123", "--no-access-log"]
    assert "127.0.0.1" in argv[1]
    assert "vite" not in str(argv).lower()
