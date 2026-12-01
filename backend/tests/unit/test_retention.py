import pytest
from app.domain.retention import RetentionClass, retention_class


@pytest.mark.parametrize(
    "path,expected",
    [
        ("projects/prj_x/sources/src_a.mp4", RetentionClass.PROTECTED),
        ("projects/prj_x/sources", RetentionClass.PROTECTED),
        ("projects/prj_x/SOURCES/src_a.mp4", RetentionClass.PROTECTED),
        ("Sources/file.mp4", RetentionClass.PROTECTED),
        ("a/sources/b", RetentionClass.PROTECTED),
        ("projects/prj_x/derived/audio_art_a.wav", RetentionClass.REGENERABLE),
        ("projects/prj_x/derived/preview_art_b.mp4", RetentionClass.REGENERABLE),
        ("projects/prj_x/artifacts/transcript_v1.json", RetentionClass.REGENERABLE),
        ("projects/prj_x/clips/clip_1/exports/export.mp4", RetentionClass.USER_OUTPUT),
        ("projects/prj_x/clips/clip_1/preview.mp4", RetentionClass.USER_OUTPUT),
        ("projects/prj_x/clips/clip_1/edl_v7.json", RetentionClass.USER_OUTPUT),
        ("projects/prj_x/logs/job_a.log", RetentionClass.LOGS),
        ("logs/worker.log", RetentionClass.LOGS),
        ("tmp/upload_a.part", RetentionClass.SCRATCH),
        ("tmp/proxy_b.part", RetentionClass.SCRATCH),
    ],
)
def test_known_layouts_classify(path: str, expected: RetentionClass) -> None:
    assert retention_class(path) is expected


@pytest.mark.parametrize(
    "path",
    [
        "",
        ".",
        "..",
        "clipforge.db",
        "worker.lock",
        "projects",
        "projects/prj_x",
        "projects/prj_x/unknown/file.bin",
        "foo/bar",
        "../evil",
        "projects/../sources/x",
        "projects/prj_x/sources/../../evil",
        "projects/prj_x/derived/../../../clipforge.db",
        "C:/outside/x.mp4",
        "\\\\host\\share\\x.mp4",
        "projects/prj_x/derived/file.mp4:stream",
        "projects/prj_x/derived/-leading",
        "projects/prj_x/derived/trailing.",
        "projects/prj_x/derived/trailing ",
        "CON.mp4",
        "projects/prj_x/derived/" + "a" * 300,
        "a" * 5000,
    ],
)
def test_invalid_or_unknown_paths_never_classify(path: str) -> None:
    assert retention_class(path) is None


@pytest.mark.parametrize(
    "path",
    [
        "projects/prj_x/sources/f.mp4",
        "projects/prj_x/SOURCES/f.mp4",
        "Sources/f",
        "a/sources/b",
        "projects/prj_x/sources/../../derived/x",
        "projects/prj_x/sources/../evil",
        "sources",
    ],
)
def test_sources_are_never_deletable(path: str) -> None:
    classified = retention_class(path)
    assert classified in {None, RetentionClass.PROTECTED}
    assert classified not in {
        RetentionClass.REGENERABLE,
        RetentionClass.USER_OUTPUT,
        RetentionClass.SCRATCH,
        RetentionClass.LOGS,
    }
