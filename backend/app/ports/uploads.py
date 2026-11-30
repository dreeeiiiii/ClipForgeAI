from typing import Protocol

from app.domain.uploads import UploadedSource


class UploadSession(Protocol):
    def write(self, chunk: memoryview) -> None: ...
    def finish(self) -> UploadedSource: ...
    def close(self) -> None: ...


class UploadStore(Protocol):
    def begin(
        self, project_id: str, filename: str, extension: str, media_type: str
    ) -> UploadSession: ...
