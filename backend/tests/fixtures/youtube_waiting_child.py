"""Test-only child that leaves scratch until its parent terminates it."""

import json
import sys
import time
from pathlib import Path

request = json.load(sys.stdin)
root = Path(request["settings"]["CLIPFORGE_DATA_DIR"])
scratch = root / "tmp" / ("upload_" + request["job_id"][4:] + ".part")
scratch.write_bytes(b"incomplete fixture")
time.sleep(60)
