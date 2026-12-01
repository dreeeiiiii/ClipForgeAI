import hashlib

PROXY_GENERATION = "generate_proxy"
PROXY_SHORT_SIDE = 480


def proxy_profile(max_long_side: int) -> str:
    return (
        f"preview-480p-short{PROXY_SHORT_SIDE}-max{max_long_side}"
        "-v1-libx264-ultrafast-crf28-aac-faststart"
    )


def proxy_cache_key(source_sha256: str, profile: str) -> str:
    return hashlib.sha256(f"{source_sha256}:{profile}".encode("ascii")).hexdigest()


def proxy_dimensions(
    width: int, height: int, max_long_side: int, target_short: int = PROXY_SHORT_SIDE
) -> tuple[int, int]:
    """Even output dimensions that fit the 480p preview box without upscaling."""
    if width <= 0 or height <= 0 or max_long_side < 2:
        raise ValueError("Source dimensions and preview bounds must be positive")
    short, long = (width, height) if width <= height else (height, width)
    scale = min(target_short / short, max_long_side / long, 1.0)
    out_width = max(2, round(width * scale))
    out_height = max(2, round(height * scale))
    out_width -= out_width % 2
    out_height -= out_height % 2
    return max(2, out_width), max(2, out_height)
