from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType


class ErrorCode(StrEnum):
    INVALID_HOST = "INVALID_HOST"
    INVALID_ORIGIN = "INVALID_ORIGIN"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    PROJECT_NOT_FOUND = "PROJECT_NOT_FOUND"
    PROJECT_CONFLICT = "PROJECT_CONFLICT"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    MEMORY_UNAVAILABLE = "MEMORY_UNAVAILABLE"
    FRONTEND_NOT_BUILT = "FRONTEND_NOT_BUILT"
    INTERNAL_ERROR = "INTERNAL_ERROR"


@dataclass(frozen=True)
class ErrorDefinition:
    status: int
    category: str
    message: str
    hint: str
    retryable: bool = False


ERRORS = MappingProxyType(
    {
        ErrorCode.INVALID_HOST: ErrorDefinition(
            400,
            "Validation",
            "Request host is not allowed.",
            "Use the local ClipForge application origin.",
        ),
        ErrorCode.INVALID_ORIGIN: ErrorDefinition(
            400,
            "Validation",
            "Request origin or ClipForge header is not allowed.",
            "Use the local ClipForge application.",
        ),
        ErrorCode.VALIDATION_ERROR: ErrorDefinition(
            422,
            "Validation",
            "Request validation failed.",
            "Correct the indicated fields and retry.",
        ),
        ErrorCode.NOT_FOUND: ErrorDefinition(
            404, "NotFound", "Resource not found.", "Check the resource address."
        ),
        ErrorCode.PROJECT_NOT_FOUND: ErrorDefinition(
            404,
            "NotFound",
            "Project not found.",
            "Check the project ID; deleted projects require include_deleted=true.",
        ),
        ErrorCode.PROJECT_CONFLICT: ErrorDefinition(
            409,
            "Validation",
            "Project deletion was refused.",
            "Finish or cancel jobs, soft delete first, and confirm purge with the project ID.",
        ),
        ErrorCode.METHOD_NOT_ALLOWED: ErrorDefinition(
            405, "Validation", "Method not allowed.", "Use a supported HTTP method."
        ),
        ErrorCode.MEMORY_UNAVAILABLE: ErrorDefinition(
            503,
            "Resource",
            "System resources could not be measured.",
            "Retry diagnostics before processing media.",
            True,
        ),
        ErrorCode.FRONTEND_NOT_BUILT: ErrorDefinition(
            503,
            "Capability",
            "Build the frontend with npm run build in frontend/.",
            "Run scripts/setup.ps1.",
        ),
        ErrorCode.INTERNAL_ERROR: ErrorDefinition(
            500,
            "Internal",
            "An unexpected internal error occurred.",
            "Inspect local logs using the trace ID.",
        ),
    }
)
