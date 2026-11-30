import pytest
from app.adapters.uploads import valid_signature


@pytest.mark.parametrize(
    "extension,header",
    [
        (".mp4", b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42"),
        (".mov", b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00qt  "),
        (".avi", b"RIFF\x04\x00\x00\x00AVI "),
        (".mkv", b"\x1a\x45\xdf\xa3\x8b\x42\x82\x88matroska"),
        (".webm", b"\x1a\x45\xdf\xa3\x87\x42\x82\x84webm"),
    ],
)
def test_matching_container_signatures(extension: str, header: bytes) -> None:
    assert valid_signature(header, extension)


@pytest.mark.parametrize(
    "extension,header",
    [
        (".mp4", b"\x00\x00\x00\x00ftypisom\x00\x00\x00\x00"),
        (".mp4", b"\x00\x00\x00\x10ftypavif\x00\x00\x00\x00"),
        (".mp4", b"\x00\x00\x00\x18ftypisom"),
        (".webm", b"\x1a\x45\xdf\xa3\x42\x82\x88matroska"),
        (".mkv", b"\x1a\x45\xdf\xa3\x42\x82\x84webm"),
        (".avi", b"RIFF\x04\x00\x00\x00WAVE"),
    ],
)
def test_mismatched_or_truncated_container_signatures(
    extension: str, header: bytes
) -> None:
    assert not valid_signature(header, extension)
