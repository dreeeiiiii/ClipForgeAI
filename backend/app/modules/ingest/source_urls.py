import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from urllib.parse import urljoin

from app.domain.errors.codes import ErrorCode
from app.domain.source_urls import (
    SourceUrlError,
    parse_source_url,
    validate_public_addresses,
    validate_url_text,
)
from app.ports.source_urls import (
    SourceHttpResponse,
    SourceHttpTransport,
    SourceResolver,
)

REDIRECTS = {301, 302, 303, 307, 308}
SAFE_HEADERS = frozenset(
    {
        "accept",
        "accept-language",
        "content-type",
        "user-agent",
        "range",
        "referer",
        "origin",
        "x-youtube-client-name",
        "x-youtube-client-version",
        "x-goog-visitor-id",
        "x-origin",
    }
)


class LimitedSourceResponse:
    def __init__(
        self, response: SourceHttpResponse, max_bytes: int, deadline: float, head: bool
    ) -> None:
        self.response = response
        self.status = response.status
        self.headers = response.headers
        self.max_bytes = max_bytes
        self.deadline = deadline
        self.head = head
        self.size = 0
        self.expected = None
        length = self.headers.get("content-length")
        if self.headers.get("content-encoding", "identity").lower() != "identity":
            raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
        if length is not None:
            if not length.isascii() or not length.isdecimal() or len(length) > 20:
                raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
            self.expected = int(length)
            if self.expected > max_bytes:
                raise SourceUrlError(ErrorCode.URL_TOO_LARGE)

    def read(self, size: int) -> bytes:
        if time.monotonic() >= self.deadline:
            raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
        if self.head:
            return b""
        chunk = self.response.read(min(size, 65536, self.max_bytes - self.size + 1))
        self.size += len(chunk)
        if self.size > self.max_bytes:
            raise SourceUrlError(ErrorCode.URL_TOO_LARGE)
        if not chunk and self.expected is not None and self.size != self.expected:
            raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
        return chunk


class SourceUrlClient:
    def __init__(
        self,
        resolver: SourceResolver,
        transport: SourceHttpTransport,
        max_bytes: int,
        timeout: float = 30,
        max_redirects: int = 5,
        *,
        auxiliary: bool = False,
    ) -> None:
        if max_bytes <= 0 or timeout <= 0 or not 0 <= max_redirects <= 5:
            raise ValueError("Invalid source URL request limits")
        self.resolver, self.transport = resolver, transport
        self.max_bytes, self.timeout, self.max_redirects = (
            max_bytes,
            timeout,
            max_redirects,
        )
        self.auxiliary = auxiliary

    def close(self) -> None:
        self.resolver.close()

    @contextmanager
    def open_response(
        self,
        value: str,
        *,
        method: str = "GET",
        headers: Mapping[str, str] | None = None,
        data: bytes | None = None,
        allow_http_errors: bool = False,
    ) -> Iterator[LimitedSourceResponse]:
        if method not in {"GET", "POST", "HEAD"} or (
            data is not None and (method != "POST" or len(data) > 1048576)
        ):
            raise SourceUrlError(ErrorCode.INVALID_URL)
        clean_headers = {}
        for key, val in (headers or {}).items():
            if key.lower() in SAFE_HEADERS:
                if (
                    len(val) > 8192
                    or not val.isascii()
                    or any(ord(c) < 32 or ord(c) == 127 for c in val)
                ):
                    raise SourceUrlError(ErrorCode.INVALID_URL)
                clean_headers[key.lower()] = val
        deadline = time.monotonic() + self.timeout
        current = parse_source_url(value, auxiliary=self.auxiliary)
        for hop in range(self.max_redirects + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
            addresses = validate_public_addresses(
                self.resolver.resolve(current.host, current.port, remaining)
            )
            if time.monotonic() >= deadline:
                raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
            context = (
                self.transport.open(current, addresses, deadline)
                if method == "GET" and not clean_headers and data is None
                else self.transport.open(
                    current,
                    addresses,
                    deadline,
                    method=method,
                    headers=clean_headers,
                    data=data,
                )
            )
            with context as response:
                if response.status in REDIRECTS:
                    if hop == self.max_redirects:
                        raise SourceUrlError(ErrorCode.URL_REDIRECT_LIMIT)
                    location = response.headers.get("location", "")
                    validate_url_text(location)
                    destination = parse_source_url(
                        urljoin(current.url, location), auxiliary=self.auxiliary
                    )
                    if current.scheme == "https" and destination.scheme != "https":
                        raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
                    if method == "POST":
                        if response.status in {301, 302, 303}:
                            method, data = "GET", None
                            clean_headers.pop("content-type", None)
                        elif destination.host != current.host:
                            raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
                    if destination.host != current.host:
                        clean_headers = {
                            k: v
                            for k, v in clean_headers.items()
                            if k in {"accept", "user-agent", "range"}
                        }
                    current = destination
                    continue
                if not allow_http_errors and not 200 <= response.status < 300:
                    raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
                yield LimitedSourceResponse(
                    response, self.max_bytes, deadline, method == "HEAD"
                )
                return

    def iter_bytes(self, value: str) -> Iterator[bytes]:
        with self.open_response(value) as response:
            while chunk := response.read(65536):
                yield chunk
