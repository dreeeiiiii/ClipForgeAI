import _winapi
import os
import time
from pathlib import Path

import pytest
from app.adapters.workspace import PathValidationError, Workspace


@pytest.mark.parametrize(
    "path",
    [
        "",
        "../outside",
        "a/../../outside",
        "C:/outside",
        "C:relative",
        "\\\\server/share/file",
        "/absolute",
        "a/file:stream",
        "a/CON.txt",
        "a/NUL",
        "a/trailing.",
        "a/trailing ",
        "a/with space",
        "a/\x00bad",
    ],
)
def test_hostile_paths_rejected(tmp_path: Path, path: str) -> None:
    with pytest.raises(PathValidationError):
        Workspace(tmp_path).resolve(path, write=True)


def test_layout_and_sources_remain_immutable_during_cleanup(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "data")
    workspace.initialize()
    project = workspace.initialize_project("prj_fixture")
    source = project / "sources/source.mp4"
    source.write_bytes(b"tiny immutable fixture")
    assert (
        workspace.resolve("projects/prj_fixture/sources/source.mp4").read_bytes()
        == b"tiny immutable fixture"
    )
    with pytest.raises(PathValidationError, match="read-only"):
        workspace.resolve("projects/prj_fixture/sources/source.mp4", write=True)
    old = workspace.resolve("tmp/old.part", write=True)
    old.write_bytes(b"scratch")
    os.utime(old, (time.time() - 7200, time.time() - 7200))
    recent = workspace.resolve("tmp/recent.part", write=True)
    recent.write_bytes(b"recent scratch")
    assert workspace.cleanup_tmp(60) == 1
    assert not old.exists() and recent.exists()
    assert workspace.cleanup_tmp(0) == 1
    assert source.read_bytes() == b"tiny immutable fixture"
    assert sorted(p.name for p in project.iterdir()) == [
        "artifacts",
        "clips",
        "derived",
        "logs",
        "sources",
    ]


def test_junction_and_root_redirection_rejected_without_touching_target(
    tmp_path: Path,
) -> None:
    workspace = Workspace(tmp_path / "data")
    workspace.initialize()
    outside = tmp_path / "outside"
    outside.mkdir()
    original = outside / "original.mp4"
    original.write_bytes(b"must survive")
    junction = workspace.root / "tmp/escape"
    _winapi.CreateJunction(str(outside), str(junction))
    try:
        with pytest.raises(PathValidationError, match="junction"):
            workspace.resolve("tmp/escape/original.mp4", write=True)
        with pytest.raises(PathValidationError):
            Workspace(junction)
        assert workspace.cleanup_tmp(0) == 0
        assert original.read_bytes() == b"must survive"
    finally:
        junction.rmdir()


def test_hard_link_writes_refused_and_original_preserved(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "data")
    workspace.initialize()
    outside = tmp_path / "original.txt"
    outside.write_bytes(b"original")
    target = workspace.root / "tmp/linked.part"
    os.link(outside, target)
    with pytest.raises(PathValidationError, match="hard-linked"):
        workspace.resolve("tmp/linked.part", write=True)
    assert workspace.cleanup_tmp(0) == 0
    assert outside.read_bytes() == b"original"


def test_cleanup_preserves_fresh_descendants_and_source_named_subtrees(
    tmp_path: Path,
) -> None:
    workspace = Workspace(tmp_path / "data")
    workspace.initialize()
    directory = workspace.resolve("tmp/stage", write=True)
    directory.mkdir()
    (directory / "fresh.part").write_bytes(b"fresh")
    os.utime(directory, (0, 0))
    assert workspace.cleanup_tmp(1) == 0
    protected = workspace.root / "tmp/protected/sources"
    protected.mkdir(parents=True)
    (protected / "source.mp4").write_bytes(b"source")
    assert workspace.cleanup_tmp(0) == 2
    assert (protected / "source.mp4").read_bytes() == b"source"


def test_settings_preserve_junction_for_startup_validation(tmp_path: Path) -> None:
    from app.config import Settings
    from app.main import create_app

    outside = tmp_path / "outside"
    outside.mkdir()
    redirected = tmp_path / "redirected"
    _winapi.CreateJunction(str(outside), str(redirected))
    try:
        settings = Settings(_env_file=None, data_dir=redirected)
        assert settings.data_dir == redirected
        with pytest.raises(PathValidationError):
            create_app(settings)
        assert not (outside / "clipforge.db").exists()
    finally:
        redirected.rmdir()
