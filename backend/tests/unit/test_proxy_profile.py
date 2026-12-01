import pytest
from app.domain.proxy import (
    PROXY_SHORT_SIDE,
    proxy_cache_key,
    proxy_dimensions,
    proxy_profile,
)


def test_cache_key_depends_on_source_hash_and_profile() -> None:
    first = proxy_cache_key("a" * 64, proxy_profile(854))
    assert first == proxy_cache_key("a" * 64, proxy_profile(854))
    assert first != proxy_cache_key("b" * 64, proxy_profile(854))
    assert first != proxy_cache_key("a" * 64, "obsolete-profile")
    assert len(first) == 64


def test_profile_is_versioned_and_includes_bounds() -> None:
    profile = proxy_profile(854)
    assert profile == proxy_profile(854)
    assert profile != proxy_profile(720)
    assert "v1" in profile and "480p" in profile and "ultrafast" in profile
    assert PROXY_SHORT_SIDE == 480


@pytest.mark.parametrize(
    "width,height,expected",
    [
        (1920, 1080, (852, 480)),
        (1080, 1920, (480, 852)),
        (960, 540, (852, 480)),
        (540, 960, (480, 852)),
        (64, 48, (64, 48)),
        (48, 64, (48, 64)),
        (1000, 1000, (480, 480)),
        (3000, 1000, (854, 284)),
        (63, 47, (62, 46)),
        (481, 271, (480, 270)),
    ],
)
def test_proxy_dimensions_fit_box_without_upscaling(
    width: int, height: int, expected: tuple[int, int]
) -> None:
    result = proxy_dimensions(width, height, 854)
    assert result == expected
    out_width, out_height = result
    assert out_width % 2 == 0 and out_height % 2 == 0
    assert out_width >= 2 and out_height >= 2
    assert out_width <= max(width, 854) and out_height <= max(height, 854)
    # Aspect ratio is preserved within one rounding step of the even output.
    source_ratio = width / height
    output_ratio = out_width / out_height
    assert output_ratio == pytest.approx(source_ratio, rel=0.05)


def test_proxy_dimensions_reject_invalid_input() -> None:
    with pytest.raises(ValueError):
        proxy_dimensions(0, 48, 854)
    with pytest.raises(ValueError):
        proxy_dimensions(64, 48, 1)
