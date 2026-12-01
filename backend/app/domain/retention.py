"""Retention classes derive from validated workspace paths (STORAGE §4).

Unknown or unsafe paths never classify as deletable: ``None`` means refuse.
"""

import re
from enum import StrEnum
from pathlib import PureWindowsPath


class RetentionClass(StrEnum):
    PROTECTED = "protected"
    REGENERABLE = "regenerable"
    USER_OUTPUT = "user_output"
    SCRATCH = "scratch"
    LOGS = "logs"


RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

_COMPONENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,254}")


def retention_class(relative_path: str) -> RetentionClass | None:
    """Classify a workspace-relative path; ``None`` refuses automatic cleanup.

    Mirrors the Workspace component rules so classification agrees with the
    write guard: any ``sources`` component is protected, and unsafe shapes
    (traversal, drive/UNC roots, ADS, reserved names) stay unclassified.
    """
    if not relative_path or len(relative_path) > 4096:
        return None
    path = PureWindowsPath(relative_path)
    if path.drive or path.root or not path.parts:
        return None
    for part in path.parts:
        if (
            part in {".", ".."}
            or not _COMPONENT.fullmatch(part)
            or part.endswith((".", " "))
            or part.split(".")[0].upper() in RESERVED
        ):
            return None
    lowered = tuple(part.lower() for part in path.parts)
    if "sources" in lowered:
        return RetentionClass.PROTECTED
    if lowered[0] == "tmp":
        return RetentionClass.SCRATCH
    if lowered[0] == "logs":
        return RetentionClass.LOGS
    if lowered[0] == "projects" and len(lowered) >= 3:
        container = lowered[2]
        if container in {"derived", "artifacts"}:
            return RetentionClass.REGENERABLE
        if container == "logs":
            return RetentionClass.LOGS
        if container == "clips":
            return RetentionClass.USER_OUTPUT
    return None
