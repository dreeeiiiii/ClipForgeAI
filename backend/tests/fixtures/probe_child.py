"""Test-only process for bounded-output and child-reaping verification."""

import sys
import time

if sys.argv[1] == "flood":
    sys.stdout.buffer.write(b"x" * 300000)
    sys.stdout.flush()
elif sys.argv[1] == "sleep":
    time.sleep(60)
