"""Isolated, single-video acquisition. Receives bounded typed stdin; no user argv."""

import json
import sys
from collections.abc import Callable
from typing import Annotated

from app.adapters.source_urls import PinnedSourceTransport, SystemSourceResolver
from app.adapters.uploads import DiskUploadStore
from app.adapters.workspace import Workspace
from app.adapters.youtube import YoutubeFormat, extract_youtube
from app.config import Settings
from app.database import create_database, verify_database
from app.domain.errors.codes import ErrorCode
from app.domain.imports import youtube_video_url
from app.domain.source_urls import SourceUrlError
from app.domain.uploads import UploadError
from app.modules.ingest.models import YoutubeJobInput
from app.modules.ingest.source_urls import SourceUrlClient
from app.modules.projects.models import ProjectId
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import text

CHILD_ERRORS = {
    2: ErrorCode.SSRF_BLOCKED,
    3: ErrorCode.INVALID_URL,
    4: ErrorCode.DISK_LOW,
    5: ErrorCode.YTDLP_UNAVAILABLE,
    6: ErrorCode.SOURCE_FORMAT_UNSUPPORTED,
    7: ErrorCode.URL_FETCH_FAILED,
    8: ErrorCode.URL_TOO_LARGE,
    9: ErrorCode.IMPORT_CANCELLED,
    10: ErrorCode.UPLOAD_STORAGE_ERROR,
    11: ErrorCode.YOUTUBE_UNAVAILABLE,
    12: ErrorCode.UPLOAD_INVALID,
}


class YoutubeChildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    settings: Settings
    project_id: ProjectId
    job_id: Annotated[str, StringConstraints(pattern=r"^job_[0-9a-f]{32}$")]
    worker_id: Annotated[str, StringConstraints(pattern=r"^worker_[0-9a-f]{32}$")]
    request: YoutubeJobInput


def acquire(
    request: YoutubeChildRequest,
    client: SourceUrlClient,
    *,
    extractor: Callable[[str, SourceUrlClient], YoutubeFormat] = extract_youtube,
) -> str:
    url = youtube_video_url(request.request.url)
    workspace = Workspace(request.settings.data_dir)
    engine = create_database(workspace.resolve("clipforge.db", write=True))
    try:
        verify_database(engine)
        import time

        with engine.connect() as connection:
            owner = connection.execute(
                text(
                    "SELECT id FROM jobs WHERE id=:id AND project_id=:project AND worker_id=:worker "
                    "AND status='running' AND lease_expires_at>:now AND cancel_requested=0"
                ),
                {
                    "id": request.job_id,
                    "project": request.project_id,
                    "worker": request.worker_id,
                    "now": time.time(),
                },
            ).first()
        if owner is None:
            raise SourceUrlError(ErrorCode.IMPORT_CANCELLED)
        # An interrupted completion can reuse its already published source.
        with engine.connect() as connection:
            previous = (
                connection.execute(
                    text("SELECT id,path,sha256 FROM sources WHERE job_id=:id"),
                    {"id": request.job_id},
                )
                .mappings()
                .first()
            )
        if previous is not None:
            import hashlib

            with workspace.resolve(previous["path"]).open("rb") as source:
                if (
                    hashlib.file_digest(source, "sha256").hexdigest()
                    != previous["sha256"]
                ):
                    raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
            return str(previous["id"])
        selected = extractor(url, client)
        extension = "." + selected.ext
        media_type = "video/mp4" if selected.ext == "mp4" else "video/webm"
        session = DiskUploadStore(
            engine,
            workspace,
            request.settings.max_upload_bytes,
            request.settings.disk_floor_bytes,
        ).begin(
            request.project_id,
            url,
            extension,
            media_type,
            kind="youtube",
            job_id=request.job_id,
            worker_id=request.worker_id,
        )
        try:
            client.max_bytes = request.settings.max_upload_bytes
            client.timeout = float(request.settings.import_timeout_seconds)
            with client.open_response(
                selected.url, headers=selected.http_headers
            ) as response:
                while chunk := response.read(65536):
                    session.write(memoryview(chunk))
            return session.finish().id
        finally:
            session.close()
    finally:
        engine.dispose()


def main() -> int:
    client = None
    try:
        payload = sys.stdin.buffer.read(16385)
        if len(payload) > 16384:
            raise SourceUrlError(ErrorCode.INVALID_URL)
        request = YoutubeChildRequest.model_validate(json.loads(payload))
        client = SourceUrlClient(
            SystemSourceResolver(), PinnedSourceTransport(), 4194304, auxiliary=True
        )
        acquire(request, client)
        return 0
    except (SourceUrlError, UploadError) as error:
        return next(
            (status for status, code in CHILD_ERRORS.items() if code == error.code), 7
        )
    except (ValueError, OSError):
        return 7
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
