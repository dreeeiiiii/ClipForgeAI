import errno
import hashlib
import logging
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import Engine, text

from app.adapters.workspace import PathValidationError, Workspace
from app.domain.errors.codes import ErrorCode
from app.domain.projects import ProjectNotFound
from app.domain.uploads import UploadedSource, UploadError

logger = logging.getLogger(__name__)


@contextmanager
def storage_errors() -> Iterator[None]:
    try:
        yield
    except PathValidationError as error:
        raise UploadError(ErrorCode.UPLOAD_INVALID) from error
    except OSError as error:
        code = (
            ErrorCode.DISK_LOW
            if error.errno == errno.ENOSPC
            else ErrorCode.UPLOAD_STORAGE_ERROR
        )
        raise UploadError(code) from error


def valid_signature(header: bytes, extension: str) -> bool:
    if extension in {".mp4", ".mov"}:
        if len(header) < 16 or header[4:8] != b"ftyp":
            return False
        box_size = int.from_bytes(header[:4], "big")
        if box_size < 16 or box_size % 4:
            return False
        brand = header[8:12]
        return (
            brand == b"qt  "
            if extension == ".mov"
            else brand
            in {
                b"isom",
                b"iso2",
                b"iso3",
                b"iso4",
                b"iso5",
                b"iso6",
                b"iso7",
                b"iso8",
                b"iso9",
                b"mp41",
                b"mp42",
                b"avc1",
                b"M4V ",
                b"dash",
            }
        )
    if extension == ".avi":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"AVI "
    if not header.startswith(b"\x1a\x45\xdf\xa3"):
        return False
    doctype = b"webm" if extension == ".webm" else b"matroska"
    return b"\x42\x82" + bytes([0x80 + len(doctype)]) + doctype in header


class DiskUploadStore:
    def __init__(
        self, engine: Engine, workspace: Workspace, max_bytes: int, disk_floor: int
    ) -> None:
        self.engine = engine
        self.workspace = workspace
        self.max_bytes = max_bytes
        self.disk_floor = disk_floor

    def begin(
        self,
        project_id: str,
        filename: str,
        extension: str,
        media_type: str,
        *,
        kind: str = "upload",
        job_id: str | None = None,
        worker_id: str | None = None,
    ) -> "DiskUploadSession":
        with self.engine.connect() as connection:
            if (
                connection.execute(
                    text("SELECT id FROM projects WHERE id=:id AND deleted_at IS NULL"),
                    {"id": project_id},
                ).first()
                is None
            ):
                raise ProjectNotFound(project_id)
        with storage_errors():
            scratch_name = f"upload_{job_id[4:] if job_id else uuid4().hex}.part"
            scratch = self.workspace.resolve(f"tmp/{scratch_name}", write=True)
            return DiskUploadSession(
                self,
                project_id,
                filename,
                extension,
                media_type,
                scratch,
                kind,
                job_id,
                worker_id,
            )


class DiskUploadSession:
    def __init__(
        self,
        store: DiskUploadStore,
        project_id: str,
        filename: str,
        extension: str,
        media_type: str,
        scratch: Path,
        kind: str = "upload",
        job_id: str | None = None,
        worker_id: str | None = None,
    ) -> None:
        self.store = store
        self.project_id = project_id
        self.filename = filename
        self.extension = extension
        self.media_type = media_type
        self.scratch = scratch
        self.kind, self.job_id, self.worker_id = kind, job_id, worker_id
        self.size = 0
        self.header = bytearray()
        self.digest = hashlib.sha256()
        self._check_disk(0)
        self.file = scratch.open("xb")

    def _check_disk(self, incoming: int) -> None:
        if (
            shutil.disk_usage(self.store.workspace.root).free - incoming
            < self.store.disk_floor
        ):
            raise UploadError(ErrorCode.DISK_LOW)

    def write(self, chunk: memoryview) -> None:
        with storage_errors():
            if self.size + len(chunk) > self.store.max_bytes:
                raise UploadError(ErrorCode.UPLOAD_TOO_LARGE)
            self._check_disk(len(chunk))
            self.file.write(chunk)
            self.digest.update(chunk)
            self.header.extend(chunk[: max(0, 4096 - len(self.header))])
            self.size += len(chunk)

    def finish(self) -> UploadedSource:
        with storage_errors():
            self.file.close()
            if not valid_signature(bytes(self.header), self.extension):
                raise UploadError(ErrorCode.UPLOAD_INVALID)
            source_id = f"src_{uuid4().hex}"
            path = f"projects/{self.project_id}/sources/{source_id}{self.extension}"
            source = UploadedSource(
                id=source_id,
                project_id=self.project_id,
                original_ref=self.filename,
                path=path,
                sha256=self.digest.hexdigest(),
                size_bytes=self.size,
                media_type=self.media_type,
                created_at=datetime.now(UTC),
                kind=self.kind,
                ingest_status="downloaded" if self.kind == "youtube" else "uploaded",
            )
            with self.store.engine.begin() as connection:
                # Serialize final publication with project deletion and purge.
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                if self.job_id is not None:
                    import time

                    active = connection.execute(
                        text(
                            "SELECT id FROM jobs WHERE id=:id AND project_id=:project AND worker_id=:worker "
                            "AND lease_expires_at>:now AND status='running' AND cancel_requested=0"
                        ),
                        {
                            "id": self.job_id,
                            "project": self.project_id,
                            "worker": self.worker_id,
                            "now": time.time(),
                        },
                    ).first()
                    if active is None:
                        raise UploadError(ErrorCode.IMPORT_CANCELLED)
                if (
                    connection.execute(
                        text(
                            "SELECT id FROM projects WHERE id=:id AND deleted_at IS NULL"
                        ),
                        {"id": self.project_id},
                    ).first()
                    is None
                ):
                    raise ProjectNotFound(self.project_id)
                connection.execute(
                    text(
                        "INSERT INTO sources(id,project_id,kind,original_ref,path,sha256,size_bytes,media_type,ingest_status,created_at,job_id) "
                        "VALUES(:id,:project_id,:kind,:original_ref,:path,:sha256,:size_bytes,:media_type,:ingest_status,:created_at,:job)"
                    ),
                    {
                        "id": source.id,
                        "project_id": source.project_id,
                        "original_ref": source.original_ref,
                        "path": source.path,
                        "sha256": source.sha256,
                        "size_bytes": source.size_bytes,
                        "media_type": source.media_type,
                        "created_at": source.created_at.timestamp(),
                        "kind": source.kind,
                        "ingest_status": source.ingest_status,
                        "job": self.job_id,
                    },
                )
                self.store.workspace.publish_upload(
                    self.scratch.name, self.project_id, source_id, self.extension
                )
            return source

    def close(self) -> None:
        try:
            self.file.close()
        except OSError:
            logger.warning("Upload scratch close failed: %s", self.scratch.name)
        if self.scratch.exists():
            try:
                self.store.workspace.resolve(
                    f"tmp/{self.scratch.name}", write=True
                ).unlink()
            except (OSError, PathValidationError):
                logger.warning(
                    "Refused unsafe or unavailable upload scratch cleanup: %s",
                    self.scratch.name,
                )
