from collections.abc import Mapping
from contextlib import AbstractContextManager
from typing import Protocol

from app.domain.source_urls import SourceUrl


class SourceResolver(Protocol):
    def resolve(self, host: str, port: int, timeout: float) -> tuple[str, ...]: ...
    def close(self) -> None: ...


class SourceHttpResponse(Protocol):
    @property
    def status(self) -> int: ...
    @property
    def headers(self) -> Mapping[str, str]: ...
    def read(self, size: int) -> bytes: ...


class SourceHttpTransport(Protocol):
    def open(
        self,
        url: SourceUrl,
        addresses: tuple[str, ...],
        deadline: float,
        *,
        method: str = "GET",
        headers: Mapping[str, str] | None = None,
        data: bytes | None = None,
    ) -> AbstractContextManager[SourceHttpResponse]: ...
