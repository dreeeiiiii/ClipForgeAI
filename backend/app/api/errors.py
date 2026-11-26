from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field
from starlette.responses import JSONResponse

from app.domain.errors.codes import ERRORS, ErrorCode


class ErrorBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    code: ErrorCode
    category: str = Field(alias="class")
    message: str
    hint: str
    retryable: bool
    trace_id: str
    at: str
    detail: list[dict[str, object]] | None = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody


def error_response(
    code: ErrorCode, *, detail: list[dict[str, object]] | None = None
) -> JSONResponse:
    definition = ERRORS[code]
    envelope = ErrorEnvelope(
        error=ErrorBody(
            code=code,
            category=definition.category,
            message=definition.message,
            hint=definition.hint,
            retryable=definition.retryable,
            trace_id=uuid4().hex,
            at=datetime.now(UTC).isoformat(),
            detail=detail,
        )
    )
    return JSONResponse(
        status_code=definition.status,
        content=envelope.model_dump(mode="json", by_alias=True, exclude_none=True),
    )
