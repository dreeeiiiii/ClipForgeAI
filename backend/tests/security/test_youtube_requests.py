from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from app.domain.imports import youtube_video_url
from app.domain.source_urls import SourceUrlError, parse_source_url
from app.modules.ingest.source_urls import SourceUrlClient

from backend.tests.security.test_source_url_client import Resolver, Response


@pytest.mark.parametrize(
    "url",
    [
        "https://rr1---sn-test.googlevideo.com/videoplayback",
        "https://sub.cdn.googlevideo.com/file",
        "https://youtubei.googleapis.com/youtubei/v1/player",
    ],
)
def test_auxiliary_hosts_require_explicit_extractor_context(url: str) -> None:
    with pytest.raises(SourceUrlError):
        parse_source_url(url)
    assert parse_source_url(url, auxiliary=True).scheme == "https"


@pytest.mark.parametrize(
    "url",
    [
        "https://googlevideo.com.evil.example/file",
        "https://evilgooglevideo.com/file",
        "http://rr1---sn-test.googlevideo.com/file",
        "https://googlevideo.com/file",
        "https://youtubei.googleapis.com.evil.example/",
        "https://rr1.googlevideo.com:8080/file",
    ],
)
def test_auxiliary_host_suffix_confusion_is_rejected(url: str) -> None:
    with pytest.raises(SourceUrlError):
        parse_source_url(url, auxiliary=True)


@pytest.mark.parametrize(
    "url",
    [
        "https://youtu.be/testvideo01",
        "https://youtube.com/watch?v=testvideo01&list=ignored",
        "https://www.youtube.com/shorts/testvideo01",
    ],
)
def test_entry_is_canonical_single_video(url: str) -> None:
    assert youtube_video_url(url) == "https://www.youtube.com/watch?v=testvideo01"


def test_post_redirect_drops_body_and_authority_headers() -> None:
    seen: list[dict[str, Any]] = []

    class Transport:
        @contextmanager
        def open(
            self, url: Any, addresses: Any, deadline: Any, **kwargs: Any
        ) -> Iterator[Response]:
            seen.append(kwargs)
            yield (
                Response(302, {"location": "https://youtu.be/next"})
                if len(seen) == 1
                else Response()
            )

    client = SourceUrlClient(Resolver(("8.8.8.8",), ("8.8.8.8",)), Transport(), 100)
    with client.open_response(
        "https://youtube.com/api",
        method="POST",
        data=b"{}",
        headers={
            "Host": "evil",
            "Cookie": "secret",
            "Authorization": "secret",
            "Content-Type": "application/json",
            "Origin": "https://youtube.com",
        },
    ) as response:
        assert response.read(64) == b"ok"
    headers = seen[0]["headers"]
    assert not {"host", "cookie", "authorization"} & headers.keys()
    assert seen[1] == {}


def test_307_cannot_forward_post_body_to_another_host() -> None:
    class Transport:
        @contextmanager
        def open(self, *args: Any, **kwargs: Any) -> Iterator[Response]:
            yield Response(307, {"location": "https://youtu.be/next"})

    client = SourceUrlClient(Resolver(), Transport(), 100)
    with (
        pytest.raises(SourceUrlError),
        client.open_response("https://youtube.com/api", method="POST", data=b"{}"),
    ):
        pass


@pytest.mark.parametrize(
    "method,headers,data",
    [
        ("CONNECT", {}, None),
        ("PUT", {}, None),
        ("GET", {}, b"body"),
        ("POST", {}, b"x" * 1048577),
        ("GET", {"User-Agent": "bad\r\nHost:evil"}, None),
    ],
)
def test_request_method_body_and_header_controls(
    method: str, headers: dict[str, str], data: bytes | None
) -> None:
    class Transport:
        def open(self, *args: Any, **kwargs: Any) -> None:
            raise AssertionError("Must reject before connecting")

    client = SourceUrlClient(Resolver(), Transport(), 100)
    with (
        pytest.raises(SourceUrlError),
        client.open_response(
            "https://youtube.com/api", method=method, headers=headers, data=data
        ),
    ):
        pass
