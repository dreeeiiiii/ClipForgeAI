import socket
import ssl
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from app.adapters.source_urls import (
    PinnedSourceConnection,
    PinnedSourceTransport,
    SystemSourceResolver,
)
from app.domain.source_urls import SourceUrlError, parse_source_url
from app.modules.ingest.source_urls import SourceUrlClient

PUBLIC_IP = "8.8.8.8"


class Resolver:
    def resolve(self, host: str, port: int, timeout: float) -> tuple[str, ...]:
        return (PUBLIC_IP,)

    def close(self) -> None:
        pass


@contextmanager
def http_server(
    body: bytes = b"tiny response",
    location: str | None = None,
    trickle: bool = False,
    tls: ssl.SSLContext | None = None,
) -> Iterator[tuple[int, list[tuple[str, str | None]]]]:
    requests: list[tuple[str, str | None]] = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            requests.append((self.path, self.headers.get("Host")))
            try:
                self.send_response(302 if location else 200)
                if location:
                    self.send_header("Location", location)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                if trickle:
                    for byte in body:
                        self.wfile.write(bytes([byte]))
                        self.wfile.flush()
                        time.sleep(0.03)
                else:
                    self.wfile.write(body)
            except OSError:
                pass

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    if tls is not None:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port, requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        assert not thread.is_alive()


def route_to_test_server(monkeypatch: Any, port: int) -> list[tuple[Any, ...]]:
    original_socket = socket.socket
    endpoints: list[tuple[Any, ...]] = []

    class RoutedSocket(original_socket):
        pinned_peer: str | None = None

        def connect(self, address: tuple[Any, ...]) -> None:
            # Test-only socket routing: production still sees/chooses a public numeric IP.
            assert address[0] == PUBLIC_IP
            endpoints.append(address)
            self.pinned_peer = address[0]
            super().connect(("127.0.0.1", port))

        def getpeername(self) -> tuple[Any, ...]:
            if self.pinned_peer is not None:
                return (self.pinned_peer, 80)
            return super().getpeername()

    def unexpected_dns(*args: object, **kwargs: object) -> None:
        raise AssertionError("Pinned transport performed a second DNS lookup")

    monkeypatch.setattr(socket, "socket", RoutedSocket)
    monkeypatch.setattr(socket, "getaddrinfo", unexpected_dns)
    return endpoints


def test_real_http_uses_numeric_address_original_host_and_no_proxy(
    monkeypatch: Any,
) -> None:
    with http_server() as (port, requests):
        endpoints = route_to_test_server(monkeypatch, port)
        monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
        monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")
        monkeypatch.setenv("ALL_PROXY", "http://127.0.0.1:1")
        client = SourceUrlClient(Resolver(), PinnedSourceTransport(), 100)
        assert (
            b"".join(client.iter_bytes("http://youtube.com/watch?v=abc"))
            == b"tiny response"
        )
    assert endpoints == [(PUBLIC_IP, 80)]
    assert requests == [("/watch?v=abc", "youtube.com")]


def test_real_redirect_to_internal_address_is_never_connected(monkeypatch: Any) -> None:
    with http_server(location="http://169.254.169.254/latest/meta-data/") as (
        port,
        requests,
    ):
        endpoints = route_to_test_server(monkeypatch, port)
        with pytest.raises(SourceUrlError) as refused:
            list(
                SourceUrlClient(Resolver(), PinnedSourceTransport(), 100).iter_bytes(
                    "http://youtu.be/a"
                )
            )
    assert refused.value.code == "SSRF_BLOCKED"
    assert len(endpoints) == len(requests) == 1


def test_real_trickled_body_cannot_extend_request_deadline(monkeypatch: Any) -> None:
    with http_server(body=b"x" * 100, trickle=True) as (port, _):
        route_to_test_server(monkeypatch, port)
        started = time.monotonic()
        with pytest.raises(SourceUrlError) as refused:
            list(
                SourceUrlClient(
                    Resolver(), PinnedSourceTransport(), 100, timeout=0.15
                ).iter_bytes("http://youtu.be/a")
            )
        elapsed = time.monotonic() - started
    assert refused.value.code == "URL_FETCH_FAILED"
    assert elapsed < 2


def test_https_keeps_default_verification_and_original_hostname(
    monkeypatch: Any,
) -> None:
    context = ssl.create_default_context()
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
    observed: list[tuple[str, bool]] = []

    class Socket:
        def settimeout(self, timeout: float) -> None:
            assert timeout > 0

        def connect(self, endpoint: tuple[object, ...]) -> None:
            assert endpoint == (PUBLIC_IP, 443)

        def getpeername(self) -> tuple[str, int]:
            return (PUBLIC_IP, 443)

        def close(self) -> None:
            pass

        def do_handshake(self) -> None:
            observed.append(("handshake", True))

    class Context:
        def wrap_socket(
            self, sock: Socket, server_hostname: str, do_handshake_on_connect: bool
        ) -> Socket:
            observed.append((server_hostname, do_handshake_on_connect))
            return sock

    monkeypatch.setattr(socket, "socket", lambda *args: Socket())
    monkeypatch.setattr(ssl, "create_default_context", lambda: Context())
    connection = PinnedSourceConnection(
        parse_source_url("https://youtu.be/a"), (PUBLIC_IP,), time.monotonic() + 2
    )
    try:
        connection.connect()
    finally:
        connection.close()
    assert observed == [("youtu.be", False), ("handshake", True)]


def test_mismatched_peer_is_refused_before_http_or_tls(monkeypatch: Any) -> None:
    closed = []

    class Socket:
        def settimeout(self, timeout: float) -> None:
            pass

        def connect(self, endpoint: tuple[object, ...]) -> None:
            pass

        def getpeername(self) -> tuple[str, int]:
            return ("127.0.0.1", 443)

        def close(self) -> None:
            closed.append(True)

    monkeypatch.setattr(socket, "socket", lambda *args: Socket())
    connection = PinnedSourceConnection(
        parse_source_url("https://youtu.be/a"), (PUBLIC_IP,), time.monotonic() + 2
    )
    with pytest.raises(SourceUrlError) as refused:
        connection.connect()
    assert refused.value.code == "SSRF_BLOCKED" and closed


def test_dns_failures_timeout_capacity_and_shutdown_are_bounded(
    monkeypatch: Any,
) -> None:
    release = threading.Event()
    started = threading.Event()

    def delayed(*args: object) -> list[tuple[Any, ...]]:
        started.set()
        assert release.wait(5)
        return [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                (PUBLIC_IP, 443),
            )
        ]

    monkeypatch.setattr(socket, "getaddrinfo", delayed)
    resolver = SystemSourceResolver()
    try:
        with pytest.raises(SourceUrlError):
            resolver.resolve("youtube.com", 443, 0.02)
        assert started.is_set()
        with pytest.raises(SourceUrlError):
            resolver.resolve("youtube.com", 443, 0.02)
    finally:
        release.set()
        resolver.close()
    with pytest.raises(SourceUrlError):
        resolver.resolve("youtube.com", 443, 1)


def test_os_dns_failure_is_redacted(monkeypatch: Any) -> None:
    def failed(*args: object) -> None:
        raise socket.gaierror("private diagnostic")

    monkeypatch.setattr(socket, "getaddrinfo", failed)
    resolver = SystemSourceResolver()
    try:
        with pytest.raises(SourceUrlError) as refused:
            resolver.resolve("youtube.com", 443, 1)
        assert str(refused.value) == "URL_FETCH_FAILED"
    finally:
        resolver.close()


@pytest.mark.parametrize(
    "host,trusted,success",
    [
        ("youtube.com", True, True),
        ("music.youtube.com", True, False),
        ("youtube.com", False, False),
    ],
)
def test_real_tls_sni_chain_and_hostname_verification(
    monkeypatch: Any, host: str, trusted: bool, success: bool
) -> None:
    fixture = Path(__file__).parents[1] / "fixtures/tls"
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(
        fixture / "source-test-cert.pem", fixture / "source-test-key.pem"
    )
    sni: list[str | None] = []
    server_context.set_servername_callback(
        lambda sock, hostname, context: sni.append(hostname)
    )
    client_context = ssl.create_default_context(
        cafile=str(fixture / "source-test-cert.pem") if trusted else None
    )
    assert (
        client_context.check_hostname
        and client_context.verify_mode == ssl.CERT_REQUIRED
    )
    with http_server(tls=server_context) as (port, requests):
        endpoints = route_to_test_server(monkeypatch, port)
        monkeypatch.setattr(ssl, "create_default_context", lambda: client_context)
        client = SourceUrlClient(Resolver(), PinnedSourceTransport(), 100)
        if success:
            assert (
                b"".join(client.iter_bytes(f"https://{host}/watch?v=abc"))
                == b"tiny response"
            )
            assert requests == [("/watch?v=abc", host)]
        else:
            with pytest.raises(SourceUrlError) as refused:
                list(client.iter_bytes(f"https://{host}/watch?v=abc"))
            assert refused.value.code == "URL_FETCH_FAILED"
            assert not requests
    assert endpoints == [(PUBLIC_IP, 443)]
    assert sni == [host]
