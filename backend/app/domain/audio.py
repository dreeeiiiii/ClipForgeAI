import hashlib

AUDIO_EXTRACTION = "extract_audio"
AUDIO_PROFILE = "asr-v1-mono-16000-s16-loudnorm-I-23-TP-2-LRA7"


def audio_cache_key(source_sha256: str, stream_index: int) -> str:
    return hashlib.sha256(
        f"{source_sha256}:{stream_index}:{AUDIO_PROFILE}".encode("ascii")
    ).hexdigest()
