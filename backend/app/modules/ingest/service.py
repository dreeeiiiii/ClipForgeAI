import unicodedata
from collections.abc import AsyncIterator
from pathlib import PurePosixPath

import anyio
from starlette.concurrency import run_in_threadpool

from app.domain.errors.codes import ErrorCode
from app.domain.uploads import UploadError
from app.modules.ingest.models import UploadResponse
from app.ports.uploads import UploadStore

CHUNK_BYTES = 65536
MEDIA_TYPES = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".avi": "video/x-msvideo",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
}


class UploadService:
    def __init__(self, store: UploadStore, max_bytes: int) -> None:
        self.store = store
        self.max_bytes = max_bytes

    async def receive(
        self,
        project_id: str,
        filename: str,
        media_type: str,
        content_length: str | None,
        chunks: AsyncIterator[bytes],
    ) -> UploadResponse:
        if (
            not filename
            or len(filename) > 255
            or any(unicodedata.category(char).startswith("C") for char in filename)
        ):
            raise UploadError(ErrorCode.UPLOAD_INVALID)
        extension = PurePosixPath(filename.replace("\\", "/")).suffix.lower()
        if MEDIA_TYPES.get(extension) != media_type:
            raise UploadError(ErrorCode.UPLOAD_INVALID)
        expected = None
        if content_length is not None:
            if not content_length.isascii() or not content_length.isdecimal():
                raise UploadError(ErrorCode.UPLOAD_INVALID)
            if len(content_length) > 20 or int(content_length) > self.max_bytes:
                raise UploadError(ErrorCode.UPLOAD_TOO_LARGE)
            expected = int(content_length)
        session = await run_in_threadpool(
            self.store.begin, project_id, filename, extension, media_type
        )
        size = 0
        try:
            async for chunk in chunks:
                size += len(chunk)
                if size > self.max_bytes:
                    raise UploadError(ErrorCode.UPLOAD_TOO_LARGE)
                view = memoryview(chunk)
                for start in range(0, len(view), CHUNK_BYTES):
                    await run_in_threadpool(
                        session.write, view[start : start + CHUNK_BYTES]
                    )
            if expected is not None and expected != size:
                raise UploadError(ErrorCode.UPLOAD_INVALID)
            return UploadResponse.model_validate(
                await run_in_threadpool(session.finish)
            )
        finally:
            with anyio.CancelScope(shield=True):
                await run_in_threadpool(session.close)
