"""Direct, IP-pinned HTTP; no proxy environment, cookies or automatic redirects."""

import http.client
import ipaddress
import socket
import ssl
import threading
import time
from collections.abc import Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from app.domain.errors.codes import ErrorCode
from app.domain.source_urls import SourceUrl, SourceUrlError, validate_public_addresses
from app.ports.source_urls import SourceHttpResponse


class SystemSourceResolver:
    def __init__(self) -> None:
        self.executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="source-dns"
        )
        self.slot = threading.BoundedSemaphore(1)

    def resolve(self, host: str, port: int, timeout: float) -> tuple[str, ...]:
        if timeout <= 0 or not self.slot.acquire(blocking=False):
            raise SourceUrlError(ErrorCode.URL_FETCH_FAILED)
        try:
            future = self.executor.submit(
                socket.getaddrinfo,
                host,
                port,
                socket.AF_UNSPEC,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
            )
        except RuntimeError as error:
            self.slot.release()
            raise SourceUrlError(ErrorCode.URL_FETCH_FAILED) from error
        future.add_done_callback(lambda _: self.slot.release())
        try:
            answers = future.result(timeout=timeout)
        except (OSError, TimeoutError) as error:
            future.cancel()
            raise SourceUrlError(ErrorCode.URL_FETCH_FAILED) from error
        return tuple(str(answer[4][0]) for answer in answers)

    def close(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=True)


def remaining_timeout(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Source URL deadline exceeded")
    return remaining


class PinnedSourceConnection(http.client.HTTPConnection):
    def __init__(
        self, url: SourceUrl, addresses: tuple[str, ...], deadline: float
    ) -> None:
        super().__init__(url.host, url.port, timeout=remaining_timeout(deadline))
        self.url = url
        self.addresses = validate_public_addresses(addresses)
        self.deadline = deadline
        self.network_socket: socket.socket | None = None

    def abort(self) -> None:
        connection = self.network_socket
        if connection is not None:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()

    def connect(self) -> None:
        for address in self.addresses:
            family = socket.AF_INET6 if ":" in address else socket.AF_INET
            connection = socket.socket(family, socket.SOCK_STREAM)
            self.network_socket = connection
            try:
                connection.settimeout(remaining_timeout(self.deadline))
                # A numeric sockaddr prevents a second hostname resolution at connect time.
                endpoint = (
                    (address, self.url.port, 0, 0)
                    if family == socket.AF_INET6
                    else (address, self.url.port)
                )
                connection.connect(endpoint)
                if ipaddress.ip_address(
                    connection.getpeername()[0]
                ) != ipaddress.ip_address(address):
                    raise SourceUrlError(ErrorCode.SSRF_BLOCKED)
                if self.url.scheme == "https":
                    context = ssl.create_default_context()
                    connection.settimeout(remaining_timeout(self.deadline))
                    connection = context.wrap_socket(
                        connection,
                        server_hostname=self.url.host,
                        do_handshake_on_connect=False,
                    )
                    self.network_socket = connection
                    connection.do_handshake()
                self.sock = connection
                return
            except OSError:
                connection.close()
            except BaseException:
                connection.close()
                raise
        raise OSError("No validated source address could be connected")


class PinnedSourceResponse:
    def __init__(
        self,
        response: http.client.HTTPResponse,
        connection: PinnedSourceConnection,
        deadline: float,
    ) -> None:
        self.response = response
        self.connection = connection
        self.deadline = deadline
        self.status = response.status
        self.headers = {name.lower(): value for name, value in response.getheaders()}

    def read(self, size: int) -> bytes:
        remaining_timeout(self.deadline)
        if self.response.isclosed():
            return b""
        if self.connection.network_socket is not None:
            self.connection.network_socket.settimeout(remaining_timeout(self.deadline))
        data = self.response.read(size)
        remaining_timeout(self.deadline)
        return data


class PinnedSourceTransport:
    @contextmanager
    def open(
        self,
        url: SourceUrl,
        addresses: tuple[str, ...],
        deadline: float,
        *,
        method: str = "GET",
        headers: Mapping[str, str] | None = None,
        data: bytes | None = None,
    ) -> Iterator[SourceHttpResponse]:
        connection = None
        response = None
        watchdog = None
        try:
            connection = PinnedSourceConnection(url, addresses, deadline)
            # Socket timeouts alone do not stop a peer that trickles bytes forever.
            watchdog = threading.Timer(remaining_timeout(deadline), connection.abort)
            watchdog.daemon = True
            watchdog.start()
            connection.request(
                method,
                url.request_target,
                body=data,
                headers={
                    **(headers or {}),
                    "Host": url.host,
                    "Accept-Encoding": "identity",
                    "Connection": "close",
                    "User-Agent": "ClipForge/0.1",
                },
            )
            response = connection.getresponse()
            remaining_timeout(deadline)
            yield PinnedSourceResponse(response, connection, deadline)
        except (OSError, http.client.HTTPException) as error:
            raise SourceUrlError(ErrorCode.URL_FETCH_FAILED) from error
        finally:
            if watchdog is not None:
                watchdog.cancel()
            if response is not None:
                response.close()
            if connection is not None:
                connection.close()
