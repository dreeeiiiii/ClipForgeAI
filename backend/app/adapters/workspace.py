"""Confined workspace paths and scratch-only cleanup; sources are read-only."""

import logging
import os
import re
import stat
import time
from pathlib import Path, PureWindowsPath

logger = logging.getLogger(__name__)
RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


class PathValidationError(ValueError):
    pass


def reject_reparse(path: Path) -> None:
    for candidate in [path, *path.parents]:
        try:
            metadata = candidate.lstat()
        except FileNotFoundError:
            continue
        if (
            stat.S_ISLNK(metadata.st_mode)
            or getattr(metadata, "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise PathValidationError("Symlink/junction/reparse paths are not allowed")


class Workspace:
    def __init__(self, root: Path) -> None:
        self.root = Path(os.path.abspath(root))
        reject_reparse(self.root)
        if self.root.exists() and not self.root.is_dir():
            raise PathValidationError("Workspace root must be a directory")

    def resolve(self, relative: str, *, write: bool = False) -> Path:
        path = PureWindowsPath(relative)
        if (
            not relative
            or len(relative) > 4096
            or path.drive
            or path.root
            or not path.parts
        ):
            raise PathValidationError("Expected a bounded workspace-relative path")
        for part in path.parts:
            if (
                part in {".", ".."}
                or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,254}", part)
                or part.endswith((".", " "))
                or part.split(".")[0].upper() in RESERVED
            ):
                raise PathValidationError("Unsafe workspace path component")
        if write and any(part.lower() == "sources" for part in path.parts):
            raise PathValidationError("Source media paths are read-only")
        target = self.root.joinpath(*path.parts)
        reject_reparse(target)
        resolved = target.resolve()
        if not resolved.is_relative_to(self.root.resolve()):
            raise PathValidationError("Path escapes the workspace")
        if (
            write
            and resolved.exists()
            and resolved.is_file()
            and resolved.stat().st_nlink > 1
        ):
            raise PathValidationError("Writing hard-linked files is not allowed")
        return resolved

    def initialize(self) -> None:
        reject_reparse(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        for name in ["projects", "tmp"]:
            self.resolve(name, write=True).mkdir(exist_ok=True)

    def initialize_project(self, project_id: str) -> Path:
        if not re.fullmatch(r"prj_[A-Za-z0-9_-]{1,80}", project_id):
            raise PathValidationError("Invalid project ID")
        for name in ["sources", "derived", "artifacts", "clips", "logs"]:
            # Creates a protected source container, never a media file.
            self.resolve(f"projects/{project_id}/{name}").mkdir(
                parents=True, exist_ok=True
            )
        return self.resolve(f"projects/{project_id}")

    def _inspect_tree(self, path: Path) -> tuple[int, float]:
        relative = path.relative_to(self.root).as_posix()
        self.resolve(relative, write=True)
        if any(part.lower() == "sources" for part in Path(relative).parts):
            raise PathValidationError("Cleanup cannot touch source containers")
        metadata = path.lstat()
        count, newest = 1, metadata.st_mtime
        if path.is_dir():
            for child in path.iterdir():
                child_count, child_time = self._inspect_tree(child)
                count += child_count
                newest = max(newest, child_time)
        return count, newest

    def publish_upload(
        self, scratch_name: str, project_id: str, source_id: str, extension: str
    ) -> str:
        """Publish a new acquisition only; ordinary source writes remain forbidden."""
        if (
            not re.fullmatch(r"upload_[0-9a-f]{32}\.part", scratch_name)
            or not re.fullmatch(r"src_[0-9a-f]{32}", source_id)
            or extension not in {".mp4", ".mov", ".avi", ".mkv", ".webm"}
        ):
            raise PathValidationError("Invalid upload publication path")
        scratch = self.resolve(f"tmp/{scratch_name}", write=True)
        self.initialize_project(project_id)
        relative = f"projects/{project_id}/sources/{source_id}{extension}"
        destination = self.resolve(relative)
        # A same-volume hard link atomically refuses an existing destination.
        # Unlink only our scratch name; never open or remove the protected source.
        os.link(scratch, destination)
        scratch.unlink()
        return relative

    def _remove_scratch(self, path: Path) -> None:
        relative = path.relative_to(self.root)
        if (
            not relative.parts
            or relative.parts[0].lower() != "tmp"
            or len(relative.parts) < 2
        ):
            raise PathValidationError("Cleanup is limited to children of tmp")
        self.resolve(relative.as_posix(), write=True)
        if path.is_dir():
            for child in path.iterdir():
                self._remove_scratch(child)
            path.rmdir()
        else:
            path.unlink()

    def cleanup_tmp(self, ttl_minutes: int) -> int:
        if ttl_minutes < 0:
            raise ValueError("Temporary TTL cannot be negative")
        scratch = self.resolve("tmp", write=True)
        if not scratch.exists():
            return 0
        cutoff = time.time() - ttl_minutes * 60
        removed = 0
        for candidate in scratch.iterdir():
            try:
                count, newest = self._inspect_tree(candidate)
                if newest <= cutoff:
                    self._remove_scratch(candidate)
                    removed += count
                    logger.info(
                        "Removed temporary path %s (%d entries)", candidate.name, count
                    )
            except (PathValidationError, OSError) as error:
                logger.warning(
                    "Refused temporary cleanup for %s: %s", candidate.name, error
                )
        return removed
