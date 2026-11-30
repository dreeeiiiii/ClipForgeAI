import time
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from app.domain.source_urls import SourceUrl, SourceUrlError
from app.modules.ingest.source_urls import SourceUrlClient


class Resolver:
    def __init__(self, *answers: tuple[str, ...]) -> None:
        self.answers = list(answers or [("8.8.8.8",)])
        self.calls: list[str] = []

    def resolve(self, host: str, port: int, timeout: float) -> tuple[str, ...]:
        self.calls.append(host)
        return self.answers.pop(0)

    def close(self) -> None:
        pass


class Response:
    def __init__(
        self,
        status: int = 200,
        headers: dict[str, str] | None = None,
        body: bytes = b"ok",
    ) -> None:
        self.status = status
        self.headers = headers or {}
        self.body = body
        self.reads: list[int] = []
        self.closed = False

    def read(self, size: int) -> bytes:
        self.reads.append(size)
        result, self.body = self.body[:size], self.body[size:]
        return result


class Transport:
    def __init__(self, *responses: Response) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[SourceUrl, tuple[str, ...]]] = []

    @contextmanager
    def open(
        self, url: SourceUrl, addresses: tuple[str, ...], deadline: float
    ) -> Iterator[Response]:
        self.calls.append((url, addresses))
        response = self.responses.pop(0)
        try:
            yield response
        finally:
            response.closed = True


def test_relative_redirects_revalidate_dns_and_pin_new_addresses() -> None:
    resolver = Resolver(("8.8.8.8",), ("1.1.1.1",))
    first, final = Response(302, {"location": "/watch?v=abc"}), Response(body=b"video")
    transport = Transport(first, final)
    client = SourceUrlClient(resolver, transport, 100)
    assert b"".join(client.iter_bytes("https://youtu.be/abc")) == b"video"
    assert resolver.calls == ["youtu.be", "youtu.be"]
    assert [call[1] for call in transport.calls] == [("8.8.8.8",), ("1.1.1.1",)]
    assert transport.calls[1][0].request_target == "/watch?v=abc"
    assert not first.reads and first.closed and final.closed


@pytest.mark.parametrize(
    "location",
    [
        "http://127.0.0.1/",
        "http://169.254.169.254/",
        "http://10.0.0.1/",
        "http://[::1]/",
        "https://youtube.com.attacker.example/",
        "https://user@youtube.com/",
        "file:///a",
        "https://youtu.be:8080/a",
        "http://youtu.be/a",
        " //127.0.0.1/",
        "\nhttps://youtu.be/a",
        "/%0d%0aHost:evil",
        "",
    ],
)
def test_redirects_to_forbidden_targets_never_connect(location: str) -> None:
    response = Response(302, {"location": location})
    resolver, transport = Resolver(), Transport(response)
    with pytest.raises(SourceUrlError):
        list(
            SourceUrlClient(resolver, transport, 100).iter_bytes("https://youtu.be/abc")
        )
    assert len(transport.calls) == 1 and len(resolver.calls) == 1
    assert response.closed and not response.reads


@pytest.mark.parametrize(
    "answers", [("127.0.0.1",), ("8.8.8.8", "192.168.1.1"), ("::1",)]
)
def test_dns_rebinding_on_same_host_redirect_is_blocked(
    answers: tuple[str, ...],
) -> None:
    response = Response(307, {"location": "/next"})
    transport = Transport(response)
    resolver = Resolver(("8.8.8.8",), answers)
    with pytest.raises(SourceUrlError) as blocked:
        list(
            SourceUrlClient(resolver, transport, 100).iter_bytes("https://youtu.be/abc")
        )
    assert blocked.value.code == "SSRF_BLOCKED"
    assert len(transport.calls) == 1 and len(resolver.calls) == 2 and response.closed


def test_initial_mixed_dns_answers_are_rejected_without_connection() -> None:
    transport = Transport()
    with pytest.raises(SourceUrlError):
        list(
            SourceUrlClient(
                Resolver(("8.8.8.8", "169.254.169.254")), transport, 100
            ).iter_bytes("https://youtube.com/")
        )
    assert not transport.calls


def test_redirect_loop_is_bounded_and_responses_closed() -> None:
    responses = [Response(302, {"location": "/loop"}) for _ in range(6)]
    transport = Transport(*responses)
    client = SourceUrlClient(Resolver(*[("8.8.8.8",)] * 6), transport, 100)
    with pytest.raises(SourceUrlError) as blocked:
        list(client.iter_bytes("https://youtu.be/abc"))
    assert blocked.value.code == "URL_REDIRECT_LIMIT"
    assert len(transport.calls) == 6
    assert all(response.closed and not response.reads for response in responses)


@pytest.mark.parametrize(
    "headers,body,code",
    [
        ({"content-length": "101"}, b"", "URL_TOO_LARGE"),
        ({}, b"x" * 101, "URL_TOO_LARGE"),
        ({"content-length": "1"}, b"x" * 101, "URL_TOO_LARGE"),
        ({"content-length": "99"}, b"short", "URL_FETCH_FAILED"),
        ({"content-length": "-1"}, b"", "URL_FETCH_FAILED"),
        ({"content-length": "nonsense"}, b"", "URL_FETCH_FAILED"),
        ({"content-encoding": "gzip"}, b"compressed", "URL_FETCH_FAILED"),
    ],
)
def test_response_limits_and_validation_close_resources(
    headers: dict[str, str], body: bytes, code: str
) -> None:
    response = Response(headers=headers, body=body)
    with pytest.raises(SourceUrlError) as refused:
        list(
            SourceUrlClient(Resolver(), Transport(response), 100).iter_bytes(
                "https://youtu.be/a"
            )
        )
    assert refused.value.code == code and response.closed
    if headers.get("content-length") == "101":
        assert not response.reads


def test_streams_with_bounded_reads_and_closes_on_early_consumer_exit() -> None:
    response = Response(body=b"x" * 100000)
    chunks = SourceUrlClient(Resolver(), Transport(response), 100000).iter_bytes(
        "https://youtu.be/a"
    )
    assert len(next(chunks)) == 65536
    chunks.close()
    assert response.closed
    assert max(response.reads) <= 65536


def test_shared_deadline_refuses_work_after_slow_resolution() -> None:
    class SlowResolver(Resolver):
        def resolve(self, host: str, port: int, timeout: float) -> tuple[str, ...]:
            time.sleep(0.02)
            return ("8.8.8.8",)

    response = Response()
    with pytest.raises(SourceUrlError):
        list(
            SourceUrlClient(
                SlowResolver(), Transport(response), 100, timeout=0.001
            ).iter_bytes("https://youtu.be/a")
        )
    assert not response.reads
