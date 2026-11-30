import time
from collections.abc import Iterator
from urllib.parse import urljoin

from app.domain.errors.codes import ErrorCode
from app.domain.source_urls import (
    SourceUrlError,
    parse_source_url,
    validate_public_addresses,
    validate_url_text,
)
from app.ports.source_urls import SourceHttpTransport, SourceResolver

REDIRECTS = {301, 302, 303, 307, 308}


class SourceUrlClient:
    def __init__(
        self,
        resolver: SourceResolver,
        transport: SourceHttpTransport,
        max_bytes: int,
        timeout: float = 30,
        max_redirects: int = 5,
    ) -> None:
        if max_bytes <= 0 or timeout <= 0 or not 0 <= max_redirects <= 5:
            raise ValueError("Invalid source URL request limits")
        self.resolver = resolver
        self.transport = transport
        self.max_bytes = max_bytes
        self.timeout = timeout
        self.max_redirects = max_redirects

    def close(self) -> None:
        self.resolver.close()

    def iter_bytes(self, value: str) -> Iterator[bytes]:
        """Every request uses this boundary; validation is not a reusable permission token."""
        deadline = time.monotonic() + self.timeout
        current = parse_source_url(value)
        for hop in range(self.max_redirects + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
            addresses = validate_public_addresses(
                self.resolver.resolve(current.host, current.port, remaining)
            )
            if time.monotonic() >= deadline:
                raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
            with self.transport.open(current, addresses, deadline) as response:
                if response.status in REDIRECTS:
                    if hop == self.max_redirects:
                        raise SourceUrlError(ErrorCode.URL_REDIRECT_LIMIT)
                    location = response.headers.get("location", "")
                    validate_url_text(location)
                    destination = parse_source_url(urljoin(current.url, location))
                    if current.scheme == "https" and destination.scheme != "https":
                        raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
                    current = destination
                    continue
                if not 200 <= response.status < 300:
                    raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
                if (
                    response.headers.get("content-encoding", "identity").lower()
                    != "identity"
                ):
                    raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
                length = response.headers.get("content-length")
                expected = None
                if length is not None:
                    if (
                        not length.isascii()
                        or not length.isdecimal()
                        or len(length) > 20
                    ):
                        raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
                    expected = int(length)
                    if expected > self.max_bytes:
                        raise SourceUrlError(ErrorCode.URL_TOO_LARGE)
                size = 0
                while True:
                    if time.monotonic() >= deadline:
                        raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
                    chunk = response.read(min(65536, self.max_bytes - size + 1))
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > self.max_bytes:
                        raise SourceUrlError(ErrorCode.URL_TOO_LARGE)
                    yield chunk
                if expected is not None and size != expected:
                    raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
                return
