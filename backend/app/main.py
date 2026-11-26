"""Composition root: dependencies are constructed once per application instance."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.config import Settings


@dataclass(frozen=True)
class Services:
    settings: Settings


class HealthResponse(BaseModel):
    status: str


def create_app(settings: Settings | None = None) -> FastAPI:
    services = Services(settings=settings if settings is not None else Settings())
    app = FastAPI(title="ClipForge AI", version="0.1.0")
    app.state.services = services
    port = services.settings.port
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if port == 80:
        hosts.update({"127.0.0.1", "localhost"})
    origins = {f"http://{host}" for host in hosts}

    def get_services() -> Services:
        return services

    def rejected(code: str, message: str) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": code,
                    "class": "Validation",
                    "message": message,
                    "hint": "Use the local ClipForge application origin.",
                    "retryable": False,
                    "trace_id": uuid4().hex,
                    "at": datetime.now(UTC).isoformat(),
                }
            },
        )

    @app.middleware("http")
    async def local_requests(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.headers.get("host", "").lower() not in hosts:
            return rejected("INVALID_HOST", "Request host is not allowed.")
        origin = request.headers.get("origin")
        if origin is not None and origin not in origins:
            return rejected("INVALID_ORIGIN", "Request origin is not allowed.")
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.headers.get("x-requested-with") != "clipforge"
        ):
            return rejected(
                "INVALID_ORIGIN",
                "State-changing requests require the ClipForge header.",
            )
        return await call_next(request)

    @app.get("/api/v1/health", response_model=HealthResponse)
    def health(deps: Annotated[Services, Depends(get_services)]) -> HealthResponse:
        return HealthResponse(status="ok")

    return app
