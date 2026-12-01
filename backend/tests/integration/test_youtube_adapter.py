import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from app.adapters.youtube import extract_youtube
from app.domain.source_urls import SourceUrl, SourceUrlError
from app.modules.ingest.source_urls import SourceUrlClient

VIDEO = "testvideo01"
MEDIA = "https://rr1---sn-test.googlevideo.com/videoplayback?id=fixture"
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42" + b"fixture"


class Resolver:
    def resolve(self, host: str, port: int, timeout: float) -> tuple[str, ...]:
        return ("8.8.8.8",)

    def close(self) -> None:
        pass


class Response:
    status = 200

    def __init__(self, body: bytes) -> None:
        self.body = body
        self.headers: dict[str, str] = {}

    def read(self, size: int) -> bytes:
        data, self.body = self.body[:size], self.body[size:]
        return data


def player_response(media_url: str = MEDIA) -> dict[str, object]:
    return {
        "playabilityStatus": {"status": "OK"},
        "videoDetails": {
            "videoId": VIDEO,
            "title": "Generated fixture",
            "lengthSeconds": "1",
            "channelId": "UCfixture",
            "author": "ClipForge fixture",
            "isLiveContent": False,
        },
        "streamingData": {
            "formats": [
                {
                    "itag": 18,
                    "url": media_url,
                    "mimeType": 'video/mp4; codecs="avc1.42001E, mp4a.40.2"',
                    "width": 64,
                    "height": 64,
                    "bitrate": 10000,
                    "audioQuality": "AUDIO_QUALITY_LOW",
                    "approxDurationMs": "1000",
                }
            ]
        },
        "microformat": {
            "playerMicroformatRenderer": {
                "publishDate": "2026-12-01",
                "uploadDate": "2026-12-01",
            }
        },
    }


class FixtureTransport:
    def __init__(self, media_url: str = MEDIA) -> None:
        self.calls: list[tuple[str, str, bytes | None]] = []
        self.player = player_response(media_url)

    @contextmanager
    def open(
        self,
        url: SourceUrl,
        addresses: tuple[str, ...],
        deadline: float,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        data: bytes | None = None,
    ) -> Iterator[Response]:
        self.calls.append((url.url, method, data))
        assert addresses == ("8.8.8.8",)
        if "/youtubei/v1/player" in url.url:
            yield Response(json.dumps(self.player).encode())
        elif "/youtubei/v1/next" in url.url:
            yield Response(
                json.dumps(
                    {
                        "contents": {
                            "twoColumnWatchNextResults": {
                                "results": {"results": {"contents": []}}
                            }
                        }
                    }
                ).encode()
            )
        elif url.host.endswith(".googlevideo.com"):
            yield Response(MP4)
        elif "/watch?" in url.url:
            html = (
                "<html><script>var ytInitialPlayerResponse = "
                + json.dumps(self.player)
                + ';var ytInitialData = {};ytcfg.set({"INNERTUBE_API_KEY":"fixture","INNERTUBE_CONTEXT":{"client":{"clientName":"WEB","clientVersion":"2.20261201"}}});</script></html>'
            )
            yield Response(html.encode())
        else:
            raise AssertionError("Unexpected extractor network request: " + url.url)


def test_actual_pinned_yt_dlp_extracts_fixture_without_native_network(
    monkeypatch: Any,
) -> None:
    def unguarded(*args: object, **kwargs: object) -> None:
        raise AssertionError("Unguarded DNS/network access")

    monkeypatch.setattr("socket.getaddrinfo", unguarded)
    transport = FixtureTransport()
    selected = extract_youtube(
        f"https://youtu.be/{VIDEO}",
        SourceUrlClient(Resolver(), transport, 4194304, auxiliary=True),
    )
    assert selected.ext == "mp4" and selected.url == MEDIA
    assert selected.acodec != "none" and selected.vcodec != "none"
    assert transport.calls
    assert any(method == "POST" for _, method, _ in transport.calls)


def test_extracted_internal_media_url_is_rejected() -> None:
    transport = FixtureTransport("http://169.254.169.254/meta")
    with pytest.raises(SourceUrlError):
        extract_youtube(
            f"https://youtu.be/{VIDEO}",
            SourceUrlClient(Resolver(), transport, 4194304, auxiliary=True),
        )
