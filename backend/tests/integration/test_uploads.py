import _winapi
import asyncio
import errno
import hashlib
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from app.adapters.projects import SqliteProjectRepository
from app.adapters.uploads import DiskUploadSession, DiskUploadStore
from app.adapters.workspace import PathValidationError, Workspace
from app.config import Settings
from app.database import create_database
from app.domain.projects import ProjectNotFound
from app.domain.uploads import UploadError
from app.modules.ingest.service import UploadService
from sqlalchemy import text
from starlette.requests import ClientDisconnect

MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42"


@pytest.fixture
def upload(app_settings: Settings) -> Any:
    engine = create_database(app_settings.data_dir / "clipforge.db")
    workspace = Workspace(app_settings.data_dir)
    workspace.initialize()
    projects = SqliteProjectRepository(engine)
    project = projects.create("Streaming")
    store = DiskUploadStore(engine, workspace, 1024 * 1024, 0)
    try:
        yield SimpleNamespace(
            engine=engine,
            workspace=workspace,
            projects=projects,
            project=project,
            store=store,
            service=UploadService(store, store.max_bytes),
        )
    finally:
        engine.dispose()


def receive(
    upload: Any, chunks: AsyncIterator[bytes], length: str | None = None
) -> Any:
    return asyncio.run(
        upload.service.receive(
            upload.project.id, "test.mp4", "video/mp4", length, chunks
        )
    )


def test_streaming_writes_are_bounded_and_source_is_exact(
    upload: Any, monkeypatch: Any
) -> None:
    sizes = []
    original_write = DiskUploadSession.write

    def checked_write(self: DiskUploadSession, chunk: memoryview) -> None:
        sizes.append(len(chunk))
        original_write(self, chunk)

    monkeypatch.setattr(DiskUploadSession, "write", checked_write)
    payload = MP4 + b"x" * 200000

    async def chunks() -> AsyncIterator[bytes]:
        yield payload[:7]
        assert list((upload.workspace.root / "tmp").glob("*.part"))
        yield payload[7:]

    source = receive(upload, chunks(), str(len(payload)))
    assert max(sizes) <= 65536 and len(sizes) > 2
    assert upload.workspace.resolve(source.path).read_bytes() == payload
    assert source.sha256 == hashlib.sha256(payload).hexdigest()
    with pytest.raises(PathValidationError):
        upload.workspace.resolve(source.path, write=True)


@pytest.mark.parametrize("failure", ["disconnect", "exception", "deleted", "length"])
def test_failure_during_stream_removes_scratch(upload: Any, failure: str) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        yield MP4
        if failure == "disconnect":
            raise ClientDisconnect()
        if failure == "exception":
            raise RuntimeError("broken receive")
        if failure == "deleted":
            upload.projects.delete(upload.project.id, purge=False)

    error = {
        "disconnect": ClientDisconnect,
        "exception": RuntimeError,
        "deleted": ProjectNotFound,
        "length": UploadError,
    }[failure]
    with pytest.raises(error):
        receive(upload, chunks(), "999" if failure == "length" else None)
    assert not list((upload.workspace.root / "tmp").iterdir())
    assert not list((upload.workspace.root / "projects").rglob("src_*"))
    with upload.engine.connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM sources")).scalar_one() == 0
        )


@pytest.mark.parametrize("midstream", [False, True])
def test_disk_floor_before_and_during_upload(
    upload: Any, monkeypatch: Any, midstream: bool
) -> None:
    free = 10000 if midstream else 0
    upload.store.disk_floor = 100
    monkeypatch.setattr(
        "app.adapters.uploads.shutil.disk_usage", lambda _: SimpleNamespace(free=free)
    )

    async def chunks() -> AsyncIterator[bytes]:
        nonlocal free
        yield MP4
        free = 100
        yield b"more data"

    with pytest.raises(UploadError) as refused:
        receive(upload, chunks())
    assert refused.value.code == "DISK_LOW"
    assert not list((upload.workspace.root / "tmp").iterdir())


def test_publish_failure_preserves_existing_source(
    upload: Any, monkeypatch: Any
) -> None:
    existing = (
        upload.workspace.initialize_project(upload.project.id)
        / "sources"
        / "original.mp4"
    )
    existing.write_bytes(b"existing source")

    def fail(*args: object) -> str:
        raise OSError(errno.ENOSPC, "full disk")

    monkeypatch.setattr(upload.workspace, "publish_upload", fail)

    async def chunks() -> AsyncIterator[bytes]:
        yield MP4

    with pytest.raises(UploadError) as refused:
        receive(upload, chunks())
    assert refused.value.code == "DISK_LOW"
    assert existing.read_bytes() == b"existing source"
    assert not list((upload.workspace.root / "tmp").iterdir())
    with upload.engine.connect() as connection:
        assert (
            connection.execute(text("SELECT COUNT(*) FROM sources")).scalar_one() == 0
        )


def test_source_junction_is_refused(upload: Any, tmp_path: Path) -> None:
    root = upload.workspace.initialize_project(upload.project.id)
    (root / "sources").rmdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    _winapi.CreateJunction(str(outside), str(root / "sources"))

    async def chunks() -> AsyncIterator[bytes]:
        yield MP4

    try:
        with pytest.raises(UploadError):
            receive(upload, chunks())
        assert not list(outside.iterdir())
        assert not list((upload.workspace.root / "tmp").iterdir())
    finally:
        (root / "sources").rmdir()


def test_cancelled_upload_cleans_partial_file(upload: Any) -> None:
    async def run() -> None:
        started = asyncio.Event()

        async def chunks() -> AsyncIterator[bytes]:
            yield MP4
            started.set()
            await asyncio.Event().wait()

        task = asyncio.create_task(
            upload.service.receive(
                upload.project.id, "test.mp4", "video/mp4", None, chunks()
            )
        )
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run())
    assert not list((upload.workspace.root / "tmp").iterdir())


def test_publication_never_replaces_existing_destination(upload: Any) -> None:
    source_id = "src_" + "a" * 32
    root = upload.workspace.initialize_project(upload.project.id)
    source = root / "sources" / (source_id + ".mp4")
    source.write_bytes(b"original")
    scratch_name = "upload_" + "b" * 32 + ".part"
    scratch = upload.workspace.resolve("tmp/" + scratch_name, write=True)
    scratch.write_bytes(MP4)
    with pytest.raises(FileExistsError):
        upload.workspace.publish_upload(
            scratch_name, upload.project.id, source_id, ".mp4"
        )
    assert source.read_bytes() == b"original"
    assert scratch.read_bytes() == MP4
