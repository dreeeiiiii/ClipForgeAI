import json
from copy import deepcopy
from typing import Any

import pytest
from app.adapters.ffprobe import parse_metadata
from app.domain.media import MediaError

HASH = "a" * 64
DOCUMENT: dict[str, Any] = {
    "program_version": {"version": "fixture"},
    "format": {"format_name": "mov,mp4", "duration": "1.0005"},
    "streams": [
        {
            "index": 0,
            "codec_type": "video",
            "codec_name": "h264",
            "width": 1920,
            "height": 1080,
            "avg_frame_rate": "30000/1001",
            "disposition": {"attached_pic": 0},
        },
        {
            "index": 1,
            "codec_type": "audio",
            "codec_name": "aac",
            "sample_rate": "48000",
            "channels": 2,
            "channel_layout": "stereo",
        },
    ],
}


def test_normalizes_exact_rate_duration_and_audio_layout() -> None:
    result = parse_metadata(json.dumps(DOCUMENT).encode(), HASH)
    assert result.duration_ms == 1001
    assert (
        result.width == 1920 and result.height == 1080 and result.video_codec == "h264"
    )
    assert result.avg_frame_rate == "30000/1001" and result.fps == pytest.approx(
        29.97002997
    )
    assert result.audio[0].channel_layout == "stereo" and result.audio[0].channels == 2
    assert result.audio[0].sample_rate_hz == 48000
    assert result.source_sha256 == HASH and result.probed_at.tzinfo is not None


def test_unknown_values_are_not_invented_and_cover_art_is_not_video() -> None:
    data = deepcopy(DOCUMENT)
    data["streams"].insert(
        0,
        {
            "index": 2,
            "codec_type": "video",
            "codec_name": "mjpeg",
            "width": 1,
            "height": 1,
            "disposition": {"attached_pic": 1},
        },
    )
    data["streams"][1]["avg_frame_rate"] = "0/0"
    data["streams"][2].pop("channel_layout")
    result = parse_metadata(json.dumps(data).encode(), HASH)
    assert result.fps is None and result.avg_frame_rate is None
    assert result.video_codec == "h264" and result.audio[0].channel_layout is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("width", 0),
        ("height", -1),
        ("width", 999999),
        ("codec_name", None),
        ("avg_frame_rate", "garbage"),
        ("avg_frame_rate", "-25/1"),
        ("avg_frame_rate", "5000/1"),
    ],
)
def test_invalid_video_fields_are_rejected(field: str, value: object) -> None:
    data = deepcopy(DOCUMENT)
    data["streams"][0][field] = value
    with pytest.raises(MediaError) as refused:
        parse_metadata(json.dumps(data).encode(), HASH)
    assert refused.value.code == "MEDIA_INVALID"


@pytest.mark.parametrize("value", ["0", "-1", "NaN", "Infinity", "1e100", "garbage"])
def test_bad_durations_are_rejected(value: str) -> None:
    data = deepcopy(DOCUMENT)
    data["format"]["duration"] = value
    with pytest.raises(MediaError):
        parse_metadata(json.dumps(data).encode(), HASH)


def test_stream_duration_fallback_rotation_and_silent_video() -> None:
    data = deepcopy(DOCUMENT)
    data["format"].pop("duration")
    data["streams"] = data["streams"][:1]
    data["streams"][0].update(duration="2.5", side_data_list=[{"rotation": -90}])
    result = parse_metadata(json.dumps(data).encode(), HASH)
    assert result.duration_source == "video_stream" and result.duration_ms == 2500
    assert result.rotation_degrees == -90 and result.audio == []


@pytest.mark.parametrize("payload", [b"not json", b"{}", b'{"streams": []}', b"[]"])
def test_malformed_probe_documents_fail_closed(payload: bytes) -> None:
    with pytest.raises(MediaError):
        parse_metadata(payload, HASH)
