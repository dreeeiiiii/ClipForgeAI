"""Source URL syntax and public-address policy; no network I/O."""

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import unquote_to_bytes, urlsplit, urlunsplit

from app.domain.errors.codes import ErrorCode

SOURCE_HOSTS = frozenset(
    {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}
)
IPV4_EXCLUSIONS = tuple(
    ipaddress.ip_network(network)
    for network in (
        "0.0.0.0/8",
        "100.64.0.0/10",
        "192.0.0.0/24",
        "198.18.0.0/15",
    )
)
IPV6_GLOBAL = ipaddress.ip_network("2000::/3")
IPV6_TRANSITION = ipaddress.ip_network("2001::/23")


class SourceUrlError(ValueError):
    def __init__(self, code: ErrorCode) -> None:
        self.code = code
        super().__init__(code.value)


def validate_url_text(value: str) -> None:
    if (
        not value
        or len(value) > 4096
        or not value.isascii()
        or any(ord(char) <= 32 or ord(char) == 127 for char in value)
        or "\\" in value
        or re.search(r"%(?![0-9a-fA-F]{2})", value)
    ):
        raise SourceUrlError(ErrorCode.INVALID_URL)
    decoded = unquote_to_bytes(value)
    if any(char < 32 or char == 127 for char in decoded) or b"\\" in decoded:
        raise SourceUrlError(ErrorCode.INVALID_URL)


@dataclass(frozen=True)
class SourceUrl:
    url: str
    scheme: str
    host: str
    port: int
    request_target: str


def parse_source_url(value: str, *, auxiliary: bool = False) -> SourceUrl:
    validate_url_text(value)
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ValueError("Not an HTTP origin")
        host = parts.hostname.lower()
        port = 443 if parts.scheme == "https" else 80
        if (
            parts.username is not None
            or parts.password is not None
            or parts.port not in {None, port}
            or parts.netloc.lower() not in {host, f"{host}:{port}"}
        ):
            raise ValueError("Ambiguous authority or unsupported port")
    except ValueError as error:
        raise SourceUrlError(ErrorCode.INVALID_URL) from error
    auxiliary_host = (
        auxiliary
        and parts.scheme == "https"
        and (
            host == "youtubei.googleapis.com"
            or re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+googlevideo\.com", host
            )
        )
    )
    if host not in SOURCE_HOSTS and not auxiliary_host:
        raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
    path = parts.path or "/"
    target = path + ("?" + parts.query if parts.query else "")
    normalized = urlunsplit((parts.scheme, host, path, parts.query, ""))
    return SourceUrl(normalized, parts.scheme, host, port, target)


def validate_public_addresses(addresses: tuple[str, ...]) -> tuple[str, ...]:
    if not addresses or len(addresses) > 64:
        raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
    for value in addresses:
        try:
            address = ipaddress.ip_address(value)
        except ValueError as error:
            raise SourceUrlError(ErrorCode.SSRF_BLOCKED) from error
        if (
            "%" in value
            or not address.is_global
            or address.is_multicast
            or address.is_reserved
            or address.is_unspecified
            or address.is_loopback
            or address.is_link_local
        ):
            raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
        if isinstance(address, ipaddress.IPv4Address):
            if any(address in network for network in IPV4_EXCLUSIONS):
                raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
        elif (
            address not in IPV6_GLOBAL
            or address in IPV6_TRANSITION
            or address.sixtofour is not None
        ):
            raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
    return tuple(dict.fromkeys(addresses))
