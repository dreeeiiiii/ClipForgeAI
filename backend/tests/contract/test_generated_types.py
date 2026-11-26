import subprocess
import sys

from app.config import REPOSITORY_ROOT


def test_frontend_types_match_pydantic_models() -> None:
    result = subprocess.run(
        [sys.executable, str(REPOSITORY_ROOT / "scripts/generate_types.py"), "--check"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
