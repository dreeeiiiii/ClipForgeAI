"""Isolated API for browser tests; no worker handlers, downloads or media processing."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import uvicorn
from app.bootstrap import initialize
from app.config import Settings
from app.main import create_app

settings = Settings(
    _env_file=None,
    host="127.0.0.1",
    port=int(os.environ["CLIPFORGE_PORT"]),
    data_dir=Path(os.environ["CLIPFORGE_DATA_DIR"]),
    ai_model="qwen3:1.7b",
)
initialize(settings)
uvicorn.run(
    create_app(settings), host="127.0.0.1", port=settings.port, access_log=False
)
