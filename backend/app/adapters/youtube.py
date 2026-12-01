"""Only imported by the isolated acquisition child; yt-dlp never downloads files."""

import io
from typing import Any

from pydantic import BaseModel, Field

from app.domain.errors.codes import ErrorCode
from app.domain.imports import youtube_video_url
from app.domain.source_urls import SourceUrlError, parse_source_url
from app.modules.ingest.source_urls import SourceUrlClient

YTDLP_VERSION = "2026.11.23"


class YoutubeFormat(BaseModel):
    url: str
    ext: str
    protocol: str = "https"
    vcodec: str | None = None
    acodec: str | None = None
    height: float | None = None
    has_drm: bool = False
    fragments: list[object] | None = None
    manifest_url: str | None = None
    http_headers: dict[str, str] = Field(default_factory=dict)


class YoutubeInfo(BaseModel):
    is_live: bool = False
    live_status: str | None = None
    formats: list[YoutubeFormat] = Field(default_factory=list, max_length=1024)


class QuietLogger:
    def debug(self, message: str) -> None:
        pass

    warning = debug
    error = debug


def extract_youtube(url: str, client: SourceUrlClient) -> YoutubeFormat:
    url = youtube_video_url(url)
    try:
        import yt_dlp  # type: ignore[import-untyped]
        from yt_dlp.extractor.youtube import YoutubeIE  # type: ignore[import-untyped]
        from yt_dlp.globals import all_plugins_loaded, plugin_dirs  # type: ignore[import-untyped]
        from yt_dlp.networking import Response  # type: ignore[import-untyped]
        from yt_dlp.networking.exceptions import HTTPError, TransportError  # type: ignore[import-untyped]
        from yt_dlp.version import __version__  # type: ignore[import-untyped]
    except ImportError as error:
        raise SourceUrlError(ErrorCode.YTDLP_UNAVAILABLE) from error
    if __version__ != YTDLP_VERSION:
        raise SourceUrlError(ErrorCode.YTDLP_UNAVAILABLE)
    all_plugins_loaded.value = True
    plugin_dirs.value = []

    class GuardedYoutubeDL(yt_dlp.YoutubeDL):  # type: ignore[misc]
        failure: ErrorCode | None = None
        requests = 0
        received = 0

        def build_request_director(self, *args: Any, **kwargs: Any) -> Any:
            raise SourceUrlError(ErrorCode.SSRF_BLOCKED)

        def urlopen(self, request: Any) -> Any:
            try:
                self.requests += 1
                if self.requests > 64:
                    raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
                with client.open_response(
                    request.url,
                    method=request.method,
                    headers=dict(request.headers),
                    data=request.data,
                    allow_http_errors=True,
                ) as response:
                    pieces = []
                    while chunk := response.read(65536):
                        self.received += len(chunk)
                        if self.received > 16777216:
                            raise SourceUrlError(ErrorCode.URL_TOO_LARGE)
                        pieces.append(chunk)
                    wrapped = Response(
                        io.BytesIO(b"".join(pieces)),
                        url=request.url,
                        headers=response.headers,
                        status=response.status,
                    )
                    if response.status >= 400:
                        raise HTTPError(wrapped)
                    return wrapped
            except SourceUrlError as error:
                self.failure = error.code
                raise TransportError(error.code.value) from error

    options = {
        "quiet": True,
        "no_warnings": True,
        "logger": QuietLogger(),
        "cachedir": False,
        "noplaylist": True,
        "skip_download": True,
        "ignoreerrors": False,
        "check_formats": False,
        "extractor_retries": 0,
        "retries": 0,
        "js_runtimes": {},
        "remote_components": [],
        "proxy": "",
        "cookiefile": None,
        "cookiesfrombrowser": None,
        "usenetrc": False,
        "postprocessors": [],
        "external_downloader": None,
        "enable_file_urls": False,
        "extractor_args": {
            "youtube": {
                "player_client": ["android_vr"],
                "player_skip": ["js"],
                "skip": ["hls", "dash"],
            }
        },
    }
    with GuardedYoutubeDL(options, auto_init=False) as downloader:
        downloader.add_info_extractor(YoutubeIE())
        try:
            raw = downloader.extract_info(url, download=False, process=False)
        except Exception as error:
            raise SourceUrlError(
                downloader.failure or ErrorCode.YOUTUBE_UNAVAILABLE
            ) from error
    info = YoutubeInfo.model_validate(raw)
    if info.is_live or info.live_status in {"is_live", "is_upcoming", "post_live"}:
        raise SourceUrlError(ErrorCode.SOURCE_FORMAT_UNSUPPORTED)
    formats = [
        item
        for item in info.formats
        if item.ext in {"mp4", "webm"}
        and item.protocol in {"http", "https"}
        and not item.has_drm
        and item.vcodec not in {None, "none"}
        and item.acodec not in {None, "none"}
        and not item.fragments
        and not item.manifest_url
    ]
    if not formats:
        raise SourceUrlError(ErrorCode.SOURCE_FORMAT_UNSUPPORTED)
    selected = max(formats, key=lambda item: item.height or 0)
    parse_source_url(selected.url, auxiliary=True)
    return selected
