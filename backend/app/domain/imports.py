import re
from urllib.parse import parse_qs, urlsplit

from app.domain.errors.codes import ErrorCode
from app.domain.source_urls import SourceUrlError, parse_source_url

IMPORT_NOTICE_VERSION = "2026-12-01-v1"
IMPORT_AUTHORIZATION_NOTICE = (
    "Import only videos you own or are authorized to use. Do not bypass DRM, "
    "access restrictions or watermarks. You are responsible for copyright and permissions."
)
YOUTUBE_IMPORT = "ingest_youtube"


def youtube_video_url(value: str) -> str:
    url = parse_source_url(value)
    parts = urlsplit(url.url)
    path = parts.path.strip("/").split("/")
    if url.host == "youtu.be" and len(path) == 1:
        video_id = path[0]
    elif path == ["watch"]:
        ids = parse_qs(parts.query).get("v", [])
        video_id = ids[0] if len(ids) == 1 else ""
    elif len(path) == 2 and path[0] in {"shorts", "embed", "live"}:
        video_id = path[1]
    else:
        video_id = ""
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) is None:
        raise SourceUrlError(ErrorCode.INVALID_URL)
    return f"https://www.youtube.com/watch?v={video_id}"
