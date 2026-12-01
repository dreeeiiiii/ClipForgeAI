"""Test-only controlled network inside a real isolated acquisition process."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worker import youtube_child

from backend.tests.integration.test_youtube_adapter import FixtureTransport, Resolver

youtube_child.SystemSourceResolver = Resolver
youtube_child.PinnedSourceTransport = FixtureTransport
raise SystemExit(youtube_child.main())
