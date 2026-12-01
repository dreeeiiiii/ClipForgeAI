from typing import Any

from app.domain.audio import audio_cache_key


def test_audio_cache_invalidates_for_source_stream_and_profile(
    monkeypatch: Any,
) -> None:
    key = audio_cache_key("a" * 64, 1)
    assert key == audio_cache_key("a" * 64, 1)
    assert key != audio_cache_key("b" * 64, 1)
    assert key != audio_cache_key("a" * 64, 2)
    monkeypatch.setattr("app.domain.audio.AUDIO_PROFILE", "future-profile")
    assert key != audio_cache_key("a" * 64, 1)
