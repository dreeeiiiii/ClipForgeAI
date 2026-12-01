"""Controlled child for audio subprocess cancellation and bounded-stderr tests."""

import sys
import time

if sys.argv[1] == "flood":
    sys.stderr.buffer.write(b"x" * 100000)
    sys.stderr.flush()
    time.sleep(10)
elif sys.argv[1] == "sleep":
    time.sleep(60)
else:
    sys.exit(3)
