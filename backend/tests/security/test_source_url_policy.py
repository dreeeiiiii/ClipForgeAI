import pytest
from app.domain.source_urls import (
    SourceUrlError,
    parse_source_url,
    validate_public_addresses,
)


@pytest.mark.parametrize(
    "value",
    [
        "http://127.0.0.1/",
        "http://localhost/",
        "http://10.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[fc00::1]/",
        "http://2130706433/",
        "http://0177.0.0.1/",
        "http://0x7f000001/",
        "http://127.1/",
        "http://[::ffff:127.0.0.1]/",
        "https://example.com/",
        "https://youtube.com.attacker.example/",
        "https://evilyoutube.com/",
        "https://youtube.com./",
        "https://youtube.com%2fattacker.example/",
        "http://hidden.onion/",
        "https://youtube.com@127.0.0.1/",
        "https://user:pass@youtube.com/",
        "https://@youtube.com/",
        "https://youtube.com:8080/",
        "https://youtube.com:0/",
        "https://youtube.com:65536/",
        "https://youtube.com:0443/",
        "https://youtube.com:/",
        "https://youtube.com:80/",
        "file:///etc/passwd",
        "ftp://youtube.com/a",
        "gopher://youtube.com/a",
        "//youtube.com/watch?v=test",
        "youtube.com/watch?v=test",
        "http:////youtube.com/a",
        "https://[broken/",
        "",
        " https://youtube.com/",
        "https://youtube.com/\n",
        "https://you\ttube.com/",
        "https://youtube.com/\\host",
        "https://youtube.com/%0d%0aHost:x",
        "https://youtube.com/%00",
        "https://youtube.com/%5c",
        "https://youtube.com/%xx",
        "https://youtube.com/" + "a" * 4096,
        "https://yоutube.com/",
        "https://youtube.com/💥",
    ],
)
def test_hostile_url_syntax_and_hosts_are_rejected(value: str) -> None:
    with pytest.raises(SourceUrlError):
        parse_source_url(value)


@pytest.mark.parametrize(
    "value",
    [
        "0.0.0.0",
        "0.1.2.3",
        "10.1.2.3",
        "100.64.0.1",
        "100.127.255.254",
        "127.0.0.1",
        "169.254.169.254",
        "172.16.0.1",
        "172.31.255.254",
        "192.168.1.1",
        "192.0.0.8",
        "192.0.2.1",
        "198.18.0.1",
        "198.51.100.1",
        "203.0.113.1",
        "224.0.0.1",
        "239.255.255.255",
        "240.0.0.1",
        "255.255.255.255",
        "::",
        "::1",
        "fc00::1",
        "fd00::1",
        "fe80::1",
        "ff02::1",
        "2001:db8::1",
        "::ffff:127.0.0.1",
        "::ffff:8.8.8.8",
        "64:ff9b::7f00:1",
        "64:ff9b:1::a00:1",
        "2002:7f00:1::",
        "2001::1",
        "2001:20::1",
        "2606:4700:4700::1111%1",
        "not-an-ip",
    ],
)
def test_nonpublic_and_transition_addresses_are_rejected(value: str) -> None:
    with pytest.raises(SourceUrlError) as blocked:
        validate_public_addresses((value,))
    assert blocked.value.code == "SSRF_BLOCKED"


def test_all_dns_answers_must_be_public() -> None:
    assert validate_public_addresses(
        ("8.8.8.8", "2606:4700:4700::1111", "8.8.8.8")
    ) == ("8.8.8.8", "2606:4700:4700::1111")
    for values in [(), ("8.8.8.8", "10.0.0.1"), ("8.8.8.8", "::1"), ("8.8.8.8",) * 65]:
        with pytest.raises(SourceUrlError):
            validate_public_addresses(values)


@pytest.mark.parametrize(
    "value,normalized",
    [
        (
            "https://WWW.YouTube.Com:443/watch?v=abc#t=1",
            "https://www.youtube.com/watch?v=abc",
        ),
        ("http://youtu.be:80/abc", "http://youtu.be/abc"),
        ("https://m.youtube.com", "https://m.youtube.com/"),
        (
            "https://music.youtube.com/watch?v=abc",
            "https://music.youtube.com/watch?v=abc",
        ),
    ],
)
def test_allowed_urls_have_unambiguous_normalization(
    value: str, normalized: str
) -> None:
    result = parse_source_url(value)
    assert result.url == normalized
    assert result.request_target.startswith("/")
