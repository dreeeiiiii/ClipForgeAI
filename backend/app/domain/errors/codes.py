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
    UPLOAD_TOO_LARGE = "UPLOAD_TOO_LARGE"
    UPLOAD_INVALID = "UPLOAD_INVALID"
    DISK_LOW = "DISK_LOW"
    UPLOAD_STORAGE_ERROR = "UPLOAD_STORAGE_ERROR"
    INVALID_URL = "INVALID_URL"
    SSRF_BLOCKED = "SSRF_BLOCKED"
    URL_FETCH_FAILED = "URL_FETCH_FAILED"
    URL_REDIRECT_LIMIT = "URL_REDIRECT_LIMIT"
    URL_TOO_LARGE = "URL_TOO_LARGE"
    QUEUE_FULL = "QUEUE_FULL"
    JOB_NOT_FOUND = "JOB_NOT_FOUND"
    IMPORT_CANCELLED = "IMPORT_CANCELLED"
    YTDLP_UNAVAILABLE = "YTDLP_UNAVAILABLE"
    YOUTUBE_UNAVAILABLE = "YOUTUBE_UNAVAILABLE"
    SOURCE_FORMAT_UNSUPPORTED = "SOURCE_FORMAT_UNSUPPORTED"
    SOURCE_NOT_FOUND = "SOURCE_NOT_FOUND"
    SOURCE_CHANGED = "SOURCE_CHANGED"
    FFPROBE_UNAVAILABLE = "FFPROBE_UNAVAILABLE"
    MEDIA_INVALID = "MEDIA_INVALID"
    MEDIA_PROBE_FAILED = "MEDIA_PROBE_FAILED"
    MEDIA_PROBE_TIMEOUT = "MEDIA_PROBE_TIMEOUT"
    MEDIA_PROBE_OUTPUT_LIMIT = "MEDIA_PROBE_OUTPUT_LIMIT"
    AUDIO_NOT_READY = "AUDIO_NOT_READY"
    AUDIO_MISSING = "AUDIO_MISSING"
    FFMPEG_UNAVAILABLE = "FFMPEG_UNAVAILABLE"
    AUDIO_EXTRACTION_FAILED = "AUDIO_EXTRACTION_FAILED"
    AUDIO_EXTRACTION_TIMEOUT = "AUDIO_EXTRACTION_TIMEOUT"
    AUDIO_ARTIFACT_NOT_FOUND = "AUDIO_ARTIFACT_NOT_FOUND"
    PROXY_NOT_READY = "PROXY_NOT_READY"
    PROXY_GENERATION_FAILED = "PROXY_GENERATION_FAILED"
    PROXY_GENERATION_TIMEOUT = "PROXY_GENERATION_TIMEOUT"
    PROXY_ARTIFACT_NOT_FOUND = "PROXY_ARTIFACT_NOT_FOUND"


@dataclass(frozen=True)
class ErrorDefinition:
    status: int
    category: str
    message: str
    hint: str
    retryable: bool = False


ERRORS = MappingProxyType(
    {
        ErrorCode.AUDIO_NOT_READY: ErrorDefinition(
            409,
            "Validation",
            "Source inspection is required for audio extraction.",
            "Complete source inspection, then submit audio extraction.",
        ),
        ErrorCode.AUDIO_MISSING: ErrorDefinition(
            400,
            "Validation",
            "Source has no audio stream.",
            "Choose a source with audio; silent video cannot be transcribed.",
        ),
        ErrorCode.FFMPEG_UNAVAILABLE: ErrorDefinition(
            503,
            "Capability",
            "FFmpeg is unavailable.",
            "Make the existing FFmpeg tool accessible on PATH.",
        ),
        ErrorCode.AUDIO_EXTRACTION_FAILED: ErrorDefinition(
            503,
            "Transient",
            "Audio extraction or validation failed.",
            "Check source integrity and workspace access, then retry.",
            True,
        ),
        ErrorCode.AUDIO_EXTRACTION_TIMEOUT: ErrorDefinition(
            503,
            "Resource",
            "Audio extraction exceeded its deadline.",
            "Try a smaller source or adjust AUDIO_TIMEOUT_SECONDS.",
            True,
        ),
        ErrorCode.AUDIO_ARTIFACT_NOT_FOUND: ErrorDefinition(
            404,
            "NotFound",
            "No verified audio artifact is registered for this source.",
            "Submit audio extraction to generate or repair the derived artifact.",
        ),
        ErrorCode.PROXY_NOT_READY: ErrorDefinition(
            409,
            "Validation",
            "Source inspection is required for preview proxy generation.",
            "Complete source inspection, then submit proxy generation.",
        ),
        ErrorCode.PROXY_GENERATION_FAILED: ErrorDefinition(
            503,
            "Transient",
            "Preview proxy generation or validation failed.",
            "Check source integrity and workspace access, then retry.",
            True,
        ),
        ErrorCode.PROXY_GENERATION_TIMEOUT: ErrorDefinition(
            503,
            "Resource",
            "Preview proxy generation exceeded its deadline.",
            "Try a smaller source or adjust PROXY_TIMEOUT_SECONDS.",
            True,
        ),
        ErrorCode.PROXY_ARTIFACT_NOT_FOUND: ErrorDefinition(
            404,
            "NotFound",
            "No verified preview proxy is registered for this source.",
            "Submit proxy generation to generate or repair the derived artifact.",
        ),
        ErrorCode.SOURCE_NOT_FOUND: ErrorDefinition(
            404,
            "NotFound",
            "Source not found.",
            "Check the source ID and project deletion state.",
        ),
        ErrorCode.SOURCE_CHANGED: ErrorDefinition(
            409,
            "Integrity",
            "Source contents changed or no longer match the recorded hash.",
            "Restore the original source or import a new copy; no source was modified.",
        ),
        ErrorCode.FFPROBE_UNAVAILABLE: ErrorDefinition(
            503,
            "Capability",
            "FFprobe is unavailable.",
            "Make the existing FFprobe tool accessible on PATH.",
        ),
        ErrorCode.MEDIA_INVALID: ErrorDefinition(
            400,
            "Validation",
            "Source has no valid supported video metadata.",
            "Use a valid MP4, MOV, AVI, MKV or WebM video with positive duration and dimensions.",
        ),
        ErrorCode.MEDIA_PROBE_FAILED: ErrorDefinition(
            503,
            "Transient",
            "Source inspection could not finish.",
            "Check source access and retry the inspection.",
            True,
        ),
        ErrorCode.MEDIA_PROBE_TIMEOUT: ErrorDefinition(
            503,
            "Resource",
            "Source inspection exceeded its deadline.",
            "Try a smaller or repaired video; the source was preserved.",
            True,
        ),
        ErrorCode.MEDIA_PROBE_OUTPUT_LIMIT: ErrorDefinition(
            400,
            "Validation",
            "Source inspection produced excessive metadata.",
            "Use a simpler supported video file.",
        ),
        ErrorCode.QUEUE_FULL: ErrorDefinition(
            503,
            "Resource",
            "The job queue is full.",
            "Wait for queued work to finish.",
            True,
        ),
        ErrorCode.JOB_NOT_FOUND: ErrorDefinition(
            404, "NotFound", "Import job not found.", "Check the job ID."
        ),
        ErrorCode.IMPORT_CANCELLED: ErrorDefinition(
            409,
            "Cancellation",
            "Import was cancelled or its worker lease was lost.",
            "Submit the import again if needed.",
        ),
        ErrorCode.YTDLP_UNAVAILABLE: ErrorDefinition(
            503,
            "Capability",
            "The required yt-dlp version is unavailable.",
            "Install the pinned backend requirements; models are not needed.",
        ),
        ErrorCode.YOUTUBE_UNAVAILABLE: ErrorDefinition(
            503,
            "Transient",
            "YouTube could not provide this video.",
            "Use a public authorized video, retry later, or upload your local recording.",
            True,
        ),
        ErrorCode.SOURCE_FORMAT_UNSUPPORTED: ErrorDefinition(
            400,
            "Validation",
            "This video has no supported direct combined MP4 or WebM stream.",
            "Live, authenticated, DRM and adaptive-only sources are unsupported; upload a local video instead.",
        ),
        ErrorCode.INVALID_URL: ErrorDefinition(
            400,
            "Validation",
            "Source URL is malformed or unsupported.",
            "Use an HTTP or HTTPS YouTube URL without credentials or custom ports.",
        ),
        ErrorCode.SSRF_BLOCKED: ErrorDefinition(
            400,
            "Validation",
            "Source URL destination is not allowed.",
            "Use an allowed YouTube host resolving only to public addresses.",
        ),
        ErrorCode.URL_FETCH_FAILED: ErrorDefinition(
            503,
            "Transient",
            "Source URL could not be read safely.",
            "Check connectivity and retry; DNS, TLS or upstream response validation failed.",
            True,
        ),
        ErrorCode.URL_REDIRECT_LIMIT: ErrorDefinition(
            400,
            "Validation",
            "Source URL exceeded the redirect limit.",
            "Use a direct YouTube URL with at most five redirects.",
        ),
        ErrorCode.URL_TOO_LARGE: ErrorDefinition(
            413,
            "Validation",
            "Source URL response exceeds the configured size limit.",
            "Choose a smaller source or adjust MAX_UPLOAD_BYTES.",
        ),
        ErrorCode.UPLOAD_TOO_LARGE: ErrorDefinition(
            413,
            "Validation",
            "Upload exceeds the configured size limit.",
            "Choose a smaller video or adjust MAX_UPLOAD_BYTES.",
        ),
        ErrorCode.UPLOAD_INVALID: ErrorDefinition(
            400,
            "Validation",
            "Upload type, content or storage path is invalid.",
            "Send a raw MP4, MOV, AVI, MKV or WebM body with matching filename and Content-Type.",
        ),
        ErrorCode.DISK_LOW: ErrorDefinition(
            503,
            "Resource",
            "Not enough free disk space to write media.",
            "Free disk space and retry; source media is never automatically removed.",
            True,
        ),
        ErrorCode.UPLOAD_STORAGE_ERROR: ErrorDefinition(
            503,
            "Resource",
            "Upload storage is unavailable.",
            "Check workspace access and retry the upload.",
            True,
        ),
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
