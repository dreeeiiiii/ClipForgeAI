# Error Handling

`STATUS: APPROVED`

**Authority for:** error taxonomy, classification, user-facing messaging, and recovery guidance.
Related: [JOB_QUEUE.md](JOB_QUEUE.md) · [API.md](API.md) · [SECURITY.md](SECURITY.md) · [PROCESSING_PIPELINE.md](PROCESSING_PIPELINE.md)

---

Phase 1 implements the used-code registry in `domain/errors/codes.py` and typed envelope in `api/errors.py`. Host/origin, validation, missing resource/method, resource measurement, missing build and unexpected-error responses share the contract. Request validation exposes field location/message/type only, not raw input; unexpected exceptions return a generic message with trace ID and local logging. Other taxonomy codes arrive with their owning features.

## 1. Principles

1. **Classify, don't dump.** Every error gets a stable code, a class, and a recommended action — never a raw traceback to the user.
2. **Fail one stage, not the pipeline.** Recovery restarts from the last checkpoint.
3. **Distinguish "wrong" from "busy."** Resource refusals are retryable states, not failures.
4. **Never fabricate success.** If a stage did not produce a validated artifact, it did not succeed.
5. **Never lose user-authored edits.** EDL versions live in the database.

## 2. Error taxonomy

| Class | Meaning | Retryable | HTTP | Examples |
| --- | --- | --- | --- | --- |
| `Validation` | Input/contract violated | After fixing input | 400/422 | `INVALID_URL`, `EDL_SCHEMA_VIOLATION`, `VALIDATION_ERROR` |
| `NotFound` | Resource absent | No | 404 | `PROJECT_NOT_FOUND`, `JOB_NOT_FOUND` |
| `Conflict` | Concurrent/consistency conflict | With new state | 409 | `EDL_VERSION_CONFLICT`, `SOURCE_CHANGED` |
| `Resource` | Not enough memory/disk | **Yes** (when resources free) | 503 | `MEMORY_UNAVAILABLE`, `DISK_LOW`, `QUEUE_FULL` |
| `Capability` | Required tool/model missing | After user action | 503 | `FFMPEG_LIBASS_MISSING`, `MODEL_NOT_INSTALLED`, `OLLAMA_UNREACHABLE` |
| `Transient` | Temporary external condition | Yes (backoff) | 503 | `DB_BUSY`, `OLLAMA_TIMEOUT` |
| `Cancellation` | User stopped it | User-initiated re-run | — | `CANCELLED_BY_USER` |
| `Degraded` | Succeeded with reduced quality | No (warning) | — | `AI_DEGRADED`, `CENTER_CROP_FALLBACK`, `DETECTOR_UNAVAILABLE` |
| `Integrity` | Data/artifact inconsistent | Targeted repair | 500 | `ARTIFACT_MISSING`, `SOURCE_HASH_MISMATCH`, `DB_INTEGRITY` |
| `Internal` | Unexpected bug | No | 500 | `UNEXPECTED_ERROR` |

### Stable code registry

Defined in one module (`domain/errors/codes.py`), each with: class, default retryability, user message template, and operator hint. Adding a code is a documentation update too.

P2-02 adds `UPLOAD_TOO_LARGE` (413, Validation), `UPLOAD_INVALID` (400, Validation), `DISK_LOW` (503, Resource, retryable) and `UPLOAD_STORAGE_ERROR` (503, Resource, retryable). All use the same redacted envelope. A disconnected client has no response channel; its partial upload is cleaned. Signature acceptance is not a claim that the media is decodable.

P2-03 adds `INVALID_URL`, `SSRF_BLOCKED` and `URL_REDIRECT_LIMIT` (400, Validation), `URL_TOO_LARGE` (413, Validation), and `URL_FETCH_FAILED` (503, Transient, retryable). The internal URL client raises `SourceUrlError` carrying only a registered code; the composition root maps it to the shared envelope. Raw URLs, DNS diagnostics and TLS errors are not reflected in the response. P2-04 integrates these codes into import submission/job status; validation alone never represents completed acquisition.

P2-04 adds `QUEUE_FULL` (503 Resource, retryable), `JOB_NOT_FOUND` (404 NotFound), `IMPORT_CANCELLED` (409 Cancellation), `YTDLP_UNAVAILABLE` (503 Capability), `YOUTUBE_UNAVAILABLE` (503 Transient, retryable) and `SOURCE_FORMAT_UNSUPPORTED` (400 Validation). Failed import status exposes the registered code from its terminal event; yt-dlp output, signed URLs and upstream diagnostics are not reflected. Unsupported direct-stream availability, login/DRM/live/adaptive/challenge requirements are failures, never fabricated successful imports. Existing upload/URL/disk errors remain applicable.

P2-05 adds SOURCE_NOT_FOUND (404 NotFound), SOURCE_CHANGED (409 Integrity), FFPROBE_UNAVAILABLE (503 Capability), MEDIA_INVALID (400 Validation), MEDIA_PROBE_FAILED (503 Transient, retryable), MEDIA_PROBE_TIMEOUT (503 Resource, retryable) and MEDIA_PROBE_OUTPUT_LIMIT (400 Validation). Existing IMPORT_CANCELLED covers requested cancellation/lost ownership. Source detail/job status expose registered codes; raw FFprobe diagnostics and local absolute paths are not reflected. Unknown rates/layouts are null; failed parsing never fabricates successful metadata.

P2-06 adds AUDIO_NOT_READY (409 Validation), AUDIO_MISSING (400 Validation), AUDIO_ARTIFACT_NOT_FOUND (404 NotFound), FFMPEG_UNAVAILABLE (503 Capability), AUDIO_EXTRACTION_FAILED (503 Transient, retryable) and AUDIO_EXTRACTION_TIMEOUT (503 Resource, retryable). Existing DISK_LOW, SOURCE_CHANGED, SOURCE_NOT_FOUND and IMPORT_CANCELLED apply. Worker status reports registered codes only; stderr/absolute paths are never reflected. A missing or damaged audio cache is regenerated on submission, without deleting source media. Failed or cancelled jobs cannot register an artifact.

P2-07 adds PROXY_NOT_READY (409 Validation), PROXY_ARTIFACT_NOT_FOUND (404 NotFound), PROXY_GENERATION_FAILED (503 Transient, retryable) and PROXY_GENERATION_TIMEOUT (503 Resource, retryable). Existing FFMPEG_UNAVAILABLE, FFPROBE_UNAVAILABLE, MEDIA_INVALID, DISK_LOW, SOURCE_CHANGED, SOURCE_NOT_FOUND and IMPORT_CANCELLED apply. Worker status reports registered codes only; FFmpeg/FFprobe stderr and absolute paths are never reflected. A missing or damaged proxy cache is regenerated on submission, without deleting source media. Failed or cancelled jobs cannot register an artifact.

## 3. Error object

Same shape everywhere (API responses, job errors, UI toasts):

```jsonc
{
  "code": "MEMORY_UNAVAILABLE",
  "class": "Resource",
  "message": "Not enough free memory to start transcription.",
  "detail": "Available 640 MB · required ~1.9 GB (includes a 1.5 GB safety reserve).",
  "hint": "Close other applications, then choose Retry. Processing resumes from the last completed step.",
  "stage": "transcribe",
  "job_id": "job_01H",
  "retryable": true,
  "retry_after_s": 15,
  "trace_id": "…",
  "at": "2026-11-26T12:04:02Z"
}
```

- `message` — plain language, states what happened.
- `detail` — measurable facts (numbers, limits, paths).
- `hint` — the concrete next action.
- `trace_id` — correlates to server logs; never expose stack traces to the UI in normal mode.

## 4. Failure scenarios by stage

| Stage | Likely failure | Handling | User guidance |
| --- | --- | --- | --- |
| 1 Import | Invalid/blocked URL, SSRF reject | Fail with code | Check URL/authorization |
| 1 Import | Upload too large / bad type | `413`/`400` | Reduce size, allowed formats |
| 2 Audio | Corrupt source stream | Fail stage | Re-import source |
| 3/7 Load model | Model not installed | `MODEL_NOT_INSTALLED` | Download instructions (never auto) |
| 3/7 Load model | RAM too low | `waiting_memory` | Close apps, retry |
| 4 Transcribe | OOM child | Retry once with fewer threads → fail | Close apps or lower threads |
| 4 Transcribe | Empty/no speech | Explicit `NO_SPEECH_DETECTED` | Check audio/language |
| 5 Persist | Schema violation | `Integrity`, fail hard | Report — data bug |
| 8–10 AI | Invalid JSON | ≤2 retries → **degrade** | Warning: reduced AI quality |
| 8–10 AI | Ollama down | `OLLAMA_UNREACHABLE`, retryable | Start Ollama, retry |
| 12 Unload | Model still resident | Halt before next stage | Retry; check Ollama |
| 13 Vision | Detector unavailable | **Degrade** to center-crop | Notice only |
| 14 EDL | Validation failure | Fail hard before render | Show failing rule (V1–V16) |
| 15 Render | FFmpeg non-zero exit | Keep log, retry once reduced | Show stage + log path |
| 15 Render | Disk low | `DISK_LOW` | Free space / cleanup |
| 16 Export | Wrong resolution/silent | Fail validation, remove partial | Re-render |
| Any | Unexpected exception | `Internal`, log stack, keep checkpoint | Report with `trace_id` |

## 5. Degradation is not failure

Some paths must keep working with reduced capability:

| Degradation | Effect | User sees |
| --- | --- | --- |
| `AI_DEGRADED` | Rule-based highlight selection used | Warning badge: AI scoring unavailable for this run |
| `CENTER_CROP_FALLBACK` | No face tracking | Notice: automatic framing unavailable, center crop used |
| `DETECTOR_UNAVAILABLE` | Vision skipped | Notice in clip detail |
| `CAPTION_STYLE_FALLBACK` | Default style applied | Warning in editor |

Degraded results are marked so the UI can distinguish "fully automatic" from "fallback used."

## 6. Logging and traceability

- Structured logs (JSON) with `trace_id`, `job_id`, `stage`, `code`.
- Per-job log file under `data/projects/<id>/logs/` including FFmpeg command (with validated args) and exit codes.
- Rotate by size/count; never log full transcripts or media contents.
- `job_events` table is the durable, queryable history of what happened.

## 7. User-facing rules

- One primary message per failure; details expandable.
- Always state what to do next (`hint`).
- Never show a stack trace by default; offer "copy diagnostics" with `trace_id`.
- Never claim a stage succeeded without a validated artifact.
- Warnings persist in the clip/job detail view — they don't disappear when a toast fades.

## 8. Recovery matrix

| Situation | Recovery |
| --- | --- |
| Browser refresh mid-job | Nothing lost — SSE reconnect + DB state |
| Worker crash | Lease expiry → restart resumes at last checkpoint |
| Stage failure | Retry policy per class; re-run from checkpoint |
| Cancellation | Re-run resumes from last checkpoint |
| OOM event | Cleanup, retry with lower threads, then fail with guidance |
| Disk full | Free space → retry; automatic cleanup of regenerable classes on confirmation |
| DB integrity failure | Report; restore from backup; **never auto-delete the database** |

## 9. Acceptance criteria

- [ ] Every error surfaces with a stable code, message, detail, and hint.
- [ ] No user-visible stack traces in normal operation.
- [ ] Resource refusals appear as retryable states, not failures.
- [ ] Degraded runs are labeled in the UI.
- [ ] A single stage failure never requires restarting the whole pipeline (MVP AC #12).
- [ ] Logs and `job_events` allow reconstructing what happened for any failed job.
- [ ] Codes are registered in one place and documented.

## 10. Future improvements

In-app diagnostics bundle export · error-rate dashboard · automatic retry scheduling when memory frees · localized error messages.
