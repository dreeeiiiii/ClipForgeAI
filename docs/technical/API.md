# API

`STATUS: APPROVED (shape and contract)`

**Authority for:** HTTP endpoints, request/response DTOs, SSE events, pagination, and the error contract.
Related: [JOB_QUEUE.md](JOB_QUEUE.md) · [SECURITY.md](SECURITY.md) · [ERROR_HANDLING.md](ERROR_HANDLING.md)

---

Phase 1 exit review: implemented errors share `ErrorEnvelope`, generated for TypeScript, with trace ID/hint and redacted unexpected exceptions. SSE cursor is an integer in 0..2^63-1. Unknown API/assets never serve SPA HTML. Future endpoints in the inventory remain planned. P2-09 wires the New Project ingestion UI to `POST /projects`, `POST /projects/{id}/sources` (both forms), `GET /source-import/authorization` and job status/cancel; the frontend `ApiError` surfaces `code`/`hint`/`detail` for inline field errors.

## 1. Conventions

| Aspect | Decision |
| --- | --- |
| Base path | `/api/v1` |
| Format | JSON, UTF-8 |
| Auth | None in MVP — **loopback binding only** ([SECURITY.md](SECURITY.md)) |
| Validation | Pydantic request models; 422 with field-level detail on failure |
| Success | Resource → `200`/`201`; action → `202` (async) or `204` |
| Progress | Server-Sent Events on `/api/v1/events` |
| Time | ISO-8601 UTC; durations in **milliseconds** as integers |
| IDs | Prefixed strings (`prj_…`, `job_…`, `clip_…`) |
| Pagination | `?limit=&cursor=` (opaque cursor) on list endpoints |

**Static frontend:** FastAPI serves the built SPA at `/`, with SPA fallback to `index.html` for client routes.

P1-03 implements `GET /api/v1/health` returning `{ "status": "ok", "database": "ok" }` after a live database query. Startup verifies schema and integrity. P1-09 adds diagnostics/resources endpoints with typed snapshots and actionable measurement failures. P1-10 adds `GET /api/v1/events`: first frame is `job_snapshot` (latest 100 jobs, current state); integer `Last-Event-ID` replays committed events in batches of 100. The resumed snapshot has no ID so it cannot skip replay. Poll interval is 1 second, keep-alive 15 seconds; unknown future cursors reset to the current sequence. P1-11 serves the built frontend at `/`; only extensionless HTML navigation gets SPA fallback. API/data/hidden paths and missing assets do not fall through. Index uses no-cache; built assets use immutable caching. Missing builds return actionable 503 at root. Other inventory endpoints remain planned.

## 2. Endpoint inventory

### System
| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/health` | Liveness: process up, DB reachable |
| GET | `/api/v1/system/diagnostics` | Run/return hardware snapshot ([RESOURCE_MANAGEMENT §3](RESOURCE_MANAGEMENT.md)) |
| GET | `/api/v1/system/resources` | Live available memory, disk, resident models |
| GET | `/api/v1/system/settings` | Effective configuration + profiles |
| PATCH | `/api/v1/system/settings` | Update configuration (validated) |
| GET | `/api/v1/system/ollama/models` | Installed models, sizes, default flags (**never downloads**) |

### Projects and sources

P2-01 implemented and verified (2026-12-01; API contracts and full quality gates pass):

- `POST /projects` accepts only `{name}` (1–200 characters, trimmed, no control characters), returns `201 ProjectResponse`. `PATCH /projects/{id}` accepts the same shape for rename. Unknown fields, including settings/path writes, are rejected with 422. Names are display data, never file paths. Project containers are created lazily by storage consumers, not by metadata creation.
- `ProjectResponse`: `id`, `name`, `status`, `settings`, `created_at`, `updated_at`, `deleted_at`; times are UTC ISO-8601. New projects have status `new`, empty settings and null `deleted_at`.
- `GET /projects?limit=50&cursor=...&include_deleted=false` returns `{items,next_cursor}`; limit 1–100, ascending generated project ID order. Cursor is the opaque last ID returned, bounded/validated; null ends pagination. Default list/detail hide deleted records; `include_deleted=true` explicitly exposes them for inspection/recovery. No restore endpoint in this task.
- `DELETE /projects/{id}` returns 204 and sets `deleted_at` without touching files; repeated soft deletion is idempotent. Missing/hidden detail or rename returns `404 PROJECT_NOT_FOUND`.
- `DELETE /projects/{id}?purge=true&confirmation={id}` permanently removes **database metadata only**, including terminal jobs/events/artifact rows. Requires an already soft-deleted project and exact ID confirmation; otherwise `409 PROJECT_CONFLICT`. All disk files remain, including sources; this action does not reclaim disk space. Physical retention/cleanup remains separate work.
- Both delete modes refuse nonterminal project jobs or live leases with `409 PROJECT_CONFLICT`. Enqueue refuses deleted/missing projects atomically. SQLite locked writes retry at most three attempts (50/100 ms delay after the configured SQLite busy timeout); no automatic HTTP/action retry. These short metadata operations are synchronous, not media background jobs. No job/progress/cancel/retry endpoints are introduced here.
- Project DTOs and error codes are generated for TypeScript; generated-type freshness and frontend gates pass. The upload contract follows; source detail/list and URL import remain planned.

P2-02 implements the upload form of `POST /api/v1/projects/{id}/sources?filename=recording.mp4`:

- Send the **raw binary request body**, with `X-Requested-With: clipforge` and a matching `Content-Type`. Multipart is not accepted. P2-04 JSON URL submissions are dispatched separately as described below. Raw receipt streaming remains independent of a multipart parser; project ingestion UI remains P2-09.
- Allowed extension/MIME pairs: `.mp4` / `video/mp4`, `.mov` / `video/quicktime`, `.avi` / `video/x-msvideo`, `.mkv` / `video/x-matroska`, `.webm` / `video/webm`. Extension matching is case-insensitive. Bounded container signatures are checked, including ISO-BMFF video/QuickTime brands, RIFF AVI and EBML document types. This is a container-signature check, **not a decodability or video-stream inspection**; full `ffprobe` validation belongs to P2-05.
- `filename` is required, bounded to 255 characters, and rejects control characters. It is display metadata only; even client paths are never used as storage paths. Generated source IDs determine the stored name.
- `MAX_UPLOAD_BYTES=2147483648` is configurable. Declared oversize is rejected before receiving the body. Streamed bytes are counted independently, including chunked requests and forged lengths; exceeding the cap returns `413 UPLOAD_TOO_LARGE`. A malformed or mismatching Content-Length, mismatched MIME/signature or empty upload returns `400 UPLOAD_INVALID`.
- Writes and hashing use at most 64 KiB slices; only the first 4096 bytes are retained for signature checking. Uploads first write to exclusive `tmp/upload_<uuid>.part` files. Scratch is removed on validation failure, receive exception, disconnect or cancellation. Disk-floor checks run before creation and before each write; `503 DISK_LOW` is retryable. Other filesystem failures return redacted `503 UPLOAD_STORAGE_ERROR`.
- Success returns **201 `UploadResponse`**: `id`, `project_id`, `kind: "upload"`, `original_ref` (client filename), workspace-relative `path`, `sha256`, `size_bytes`, `media_type`, `ingest_status: "uploaded"`, and UTC `created_at`. This is a durable upload receipt; it does not claim media inspection or enqueue processing. Source detail/list APIs remain later work.
- Missing or soft-deleted projects return `404 PROJECT_NOT_FOUND`. Final publication checks the project again under the SQLite writer lock shared with deletion. Publication never replaces existing files; all source-write and metadata-only purge protections remain in force.

P2-03 adds the internal source URL validation and pinned-request boundary documented in [SECURITY](SECURITY.md#p2-03-implemented-request-boundary). P2-04 integrates it into the URL import contract below; validation success alone is not a media-import result.

#### P2-04 URL import

Read `GET /api/v1/source-import/authorization` for `{version,text}`. The same notice is displayed on the dashboard from generated constants. Only submit videos you own or are authorized to use; no DRM/access/watermark bypass is supported.

`POST /api/v1/projects/{id}/sources` also accepts `Content-Type: application/json` and `X-Requested-With: clipforge`:

```json
{"kind":"youtube","url":"https://youtu.be/<11-character-video-id>","authorized":true,"notice_version":"2026-12-01-v1"}
```

- JSON input is streamed into a bounded 8192-byte buffer; no video body is buffered. Unknown fields, missing/false/coerced acknowledgement or stale notice version return 422. Malformed JSON/URLs return a registered 400 error. Only individual watch/shorts/embed/live-link/short-link video IDs are accepted, canonicalized to HTTPS watch URLs; a live link does not make live streaming supported. Playlist-only links and arbitrary downloader options are refused.
- Success is **202 `ImportJobResponse`**, with `job_id`, `project_id`, `status`, `cancel_requested`, nullable `source_id` and nullable `error_code`. Submission persists the canonical URL, notice version, explicit acknowledgement and acknowledgement time in the job input; it performs no source-network request in the API. Queue saturation returns `503 QUEUE_FULL`; missing/deleted projects return 404.
- Poll `GET /api/v1/jobs/{job_id}` for this import job's state. `POST /api/v1/jobs/{job_id}/cancel` returns 202 and requests cancellation; the worker honors it and reaps its child. A queued cancellation waits for worker reconciliation/claim. Cancellation after source publication does not delete the source or undo committed acquisition. These status/cancel endpoints also support P2-05 source inspection, P2-06 audio extraction and P2-07 preview proxy jobs; other job types remain unexposed.
- The worker invokes a fixed Python module command for the isolated pinned yt-dlp adapter, with a bounded typed stdin payload. Extractor requests and the selected media stream use validated, IP-pinned transport; no stock network-handler fallback is allowed. No downloader CLI options, cookies, credentials, plugins, external executors, JS runtimes or remote components are accepted or auto-downloaded.
- This baseline supports **public individual videos with a direct combined MP4/WebM audio+video stream**. It does not merge adaptive tracks, download HLS/DASH fragments, process live streams, solve JS/signature/PO-token challenges, sign in, or bypass DRM. Unsupported sources fail clearly; local upload remains available. The highest reported combined-stream height is preferred, within the configured byte limit. No quality or performance guarantee is made.
- `completed` means a new immutable source was downloaded, incrementally hashed and container-signature checked, with a durable `sources` receipt. It does not mean ffprobe inspection, transcription, rendering or full-pipeline completion. `source_id` identifies the receipt; source detail/list and full import controls remain later tasks. Full media inspection remains P2-05.
- `IMPORT_TIMEOUT_SECONDS=1800` bounds the whole child process (10–7200 configurable seconds). Download bytes/disk floor reuse upload settings. Child acquisition requires a current running-job lease and no cancellation both before extraction and before publication. A unique source/job association supports reuse after interrupted completion; files are checked against the stored hash before reuse. Sources remain preserved by metadata purge.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/projects` | List projects |
| POST | `/api/v1/projects` | Create project |
| GET | `/api/v1/projects/{id}` | Project detail |
| PATCH | `/api/v1/projects/{id}` | Rename / update settings |
| DELETE | `/api/v1/projects/{id}?purge=` | Soft delete or purge (confirm required for purge) |
| POST | `/api/v1/projects/{id}/sources` | Raw upload with `?filename=` → 201; acknowledged YouTube JSON request → 202 |
| GET | `/api/v1/projects/{id}/sources` | List sources with metadata |
| GET | `/api/v1/sources/{id}` | Source detail and persisted inspection metadata (implemented P2-05) |
| DELETE | `/api/v1/sources/{id}` | Remove source (confirmed) |
| GET | `/api/v1/projects/{id}/artifacts` | Artifact registry: sources + derived with retention classes (implemented P2-08) |

#### P2-05 source inspection

- `POST /api/v1/sources/{source_id}/inspect` queues a read-only inspection and returns **202 InspectionJobResponse** with job/project/source IDs, status and cancellation flag. It accepts a source ID only; clients cannot supply a path, executable or FFprobe options. Repeated requests reuse an already pending inspection; a completed/failed/cancelled inspection can be requested again. The existing queue bound applies (503 QUEUE_FULL). Missing sources and sources in deleted projects return 404 SOURCE_NOT_FOUND.
- `GET /api/v1/sources/{source_id}` returns **SourceResponse** with the immutable receipt, nullable duration_ms/width/height/video_codec/fps columns, nullable versioned metadata, latest inspection job/status and a registered failure code. Job status/cancel use the existing job endpoints. Acquisition remains separate: upload 201 or completed URL acquisition does not automatically enqueue inspection or imply inspected media.
- The metadata payload records schema version 1, original source SHA-256, UTC probe time and FFprobe version; container name; duration in integer milliseconds and its format/video-stream provenance; selected video stream index, coded dimensions, video codec, reported average rate as both exact rational and float, and signalled rotation in degrees; all audio stream indices/codecs, sample rates, channel counts and reported layouts.
- The lowest-index non-attached-picture video stream is selected. Positive finite duration/dimensions and known codecs are required. Missing format duration can use the video stream duration. Average FPS stays null when unknown (no nominal-rate guess); unknown audio layout stays null, and silent video has an empty audio list. Coded dimensions are not swapped for rotation. This is metadata inspection, not a full-file decoding/playability guarantee.
- The worker launches the existing FFprobe executable with fixed list-form argv and no shell. `PROBE_TIMEOUT_SECONDS=30` (configurable 1–120) covers hashing and inspection. Output is capped at 256 KiB JSON and 64 KiB diagnostics; protocol/demuxer restrictions prohibit network/playlist traversal, MOV external references are disabled, and probe effort is bounded. Cancellation, timeout or excess output terminates/reaps the child. Standard Windows environment paths are retained; FFREPORT and proxy settings are not inherited.
- SHA-256 and size are checked before and after the probe with bounded reads; changed sources return SOURCE_CHANGED. Validated facts persist only for the current inspection's active worker/lease with no cancellation, under the same SQLite writer serialization used for deletion. Sources are never rewritten, moved or removed.
- Metadata is nullable until inspection succeeds. Reinspection marks the source pending while retaining any previous facts; consumers must check the latest inspection status and source hash before treating it as ready. Failure/cancellation preserve the original file and any last successful facts. Confirmed project purge remains metadata-only and removes inspection job references safely.
- Full ingestion UI, automatic pipeline chaining, proxy creation and source-artifact retention remain later tasks. The source metadata JSON lives in SQLite at this stage; no metadata sidecar is written into protected source containers.

#### P2-06 source audio

- `POST /api/v1/sources/{source_id}/audio` returns **202 AudioJobResponse** and queues an explicit `extract_audio` worker job. The request supplies only a source ID. Completed inspection with matching source hash is required (409 AUDIO_NOT_READY); a source without an audio stream returns 400 AUDIO_MISSING. Missing/deleted sources return 404 SOURCE_NOT_FOUND. Pending duplicate submissions share one job and the existing queue bound applies.
- `GET /api/v1/sources/{source_id}/audio` returns the latest registered **AudioArtifact** metadata for the current source/profile, or 404 AUDIO_ARTIFACT_NOT_FOUND. Fields include artifact/producing-job/source IDs, relative path, source/output hashes, cache key, profile, size, actual duration, sample rate, channels and sample width. This endpoint returns the database record; file integrity is rechecked by the worker on reuse. File streaming and ingestion UI remain later work.
- Existing `GET /api/v1/jobs/{job_id}` and `POST /api/v1/jobs/{job_id}/cancel` support audio jobs. `completed` means verified audio is durably registered, not transcription or pipeline completion. Each successful job records an `audio_ready` event containing its artifact and `cache_hit` flag; a cache hit retains the original producing job ID. Registration and the stage-2 checkpoint commit together, preventing cancellation from racing an accepted result.
- The fixed, versioned [audio profile](PROCESSING_PIPELINE.md#p2-06-implemented-audio-stage) selects the lowest-index audio stream. Clients cannot supply commands, filters, paths or options. `AUDIO_TIMEOUT_SECONDS=1800` (1–7200) covers hashing, extraction and validation. No models or dependencies are downloaded.

#### P2-07 preview proxy

- `POST /api/v1/sources/{source_id}/proxy` returns **202 ProxyJobResponse** and queues an explicit `generate_proxy` worker job. The request supplies only a source ID. Completed inspection with matching source hash is required (409 PROXY_NOT_READY). Missing/deleted sources return 404 SOURCE_NOT_FOUND. Pending duplicate submissions share one job and the existing queue bound applies.
- `GET /api/v1/sources/{source_id}/proxy` returns the latest registered **ProxyArtifact** metadata for the current source/profile, or 404 PROXY_ARTIFACT_NOT_FOUND. Fields include artifact/producing-job/source IDs, relative MP4 path, source/output hashes, cache key, profile, size, actual duration and even output width/height. This endpoint returns the database record; file integrity is rechecked by the worker on reuse. File streaming and the editor scrubbing consumer remain later work.
- Existing `GET /api/v1/jobs/{job_id}` and `POST /api/v1/jobs/{job_id}/cancel` support proxy jobs. `completed` means a verified proxy is durably registered, not editor readiness or pipeline completion. Each successful job records a `proxy_ready` event containing its artifact and `cache_hit` flag; a cache hit retains the original producing job ID. Registration and the stage-2 checkpoint commit together, preventing cancellation from racing an accepted result.
- The fixed, versioned [preview profile](PROCESSING_PIPELINE.md#p2-07-implemented-preview-proxy-stage) scales without upscaling into an even 480p-class box derived from `PREVIEW_HEIGHT`. Clients cannot supply commands, filters, paths or options. `PROXY_TIMEOUT_SECONDS=1800` (1–7200) covers hashing, generation and validation. No models or dependencies are downloaded.

#### P2-08 artifact registry

- `GET /api/v1/projects/{project_id}/artifacts` returns **ArtifactRegistryResponse** for a non-deleted project: `project_id`, `artifact_ttl_days` (effective `ARTIFACT_TTL_DAYS`, default 30), `sources[]`, `artifacts[]` and `totals[]`. Missing projects return 404 PROJECT_NOT_FOUND; an unknown ID shape returns 422; deleted/purged projects return 404.
- `RegistrySource` carries the immutable receipt fields (`id`, `original_ref`, `path`, `sha256`, `size_bytes`, `media_type`, `ingest_status`, `created_at`) with `retention_class: "protected"` — sources are never classified as deletable; the adapter raises if a source row escapes the sources container.
- `RegistryArtifact` carries `id`, `job_id`, `source_id`, `stage`, `kind`, `path`, `sha256`, `size_bytes`, `created_at` and a computed `retention_class` (`"regenerable"`, `"user_output"`, `"logs"`, `"scratch"`, or `null` when the path is invalid/unclassifiable). Classification happens at read time from the validated path; there is no stored class to drift.
- `totals[]` aggregates `count` and `size_bytes` per retention class over the returned rows; unclassifiable artifacts are excluded from totals. The endpoint is read-only and never deletes, prunes or rewrites anything; physical cleanup remains P8-05.
- Worker startup additionally logs registered artifacts that are missing or have invalid/junctioned paths (log-only, no deletion). No job type, no queue interaction and no migration are introduced.

### Processing
| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/v1/projects/{id}/jobs` | Enqueue pipeline job → `202 {job_id}` |
| GET | `/api/v1/jobs` | List jobs (`status=` filter) |
| GET | `/api/v1/jobs/{id}` | Job detail + stage list |
| GET | `/api/v1/jobs/{id}/events` | Job event history |
| POST | `/api/v1/jobs/{id}/cancel` | Request cancellation |
| POST | `/api/v1/jobs/{id}/retry` | Retry from last checkpoint |

### Clips, EDL, export
| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/projects/{id}/clips` | Generated clips gallery |
| GET | `/api/v1/clips/{id}` | Clip detail + scores (labeled as estimates) |
| GET | `/api/v1/clips/{id}/edl` | Current EDL version |
| PUT | `/api/v1/clips/{id}/edl` | Create new EDL version (validated) |
| GET | `/api/v1/clips/{id}/edl/versions` | Version history |
| POST | `/api/v1/clips/{id}/edl/rollback` | Activate a prior version |
| POST | `/api/v1/clips/{id}/render` | Render preview or export → `202 {job_id}` |
| GET | `/api/v1/clips/{id}/exports` | Export history |
| GET | `/api/v1/clips/{id}/preview` | Stream preview MP4 (range requests) |
| GET | `/api/v1/artifacts/{id}/file` | Stream a file artifact (path-validated) |

## 3. Sample interactions

**Enqueue:**
```http
POST /api/v1/projects/prj_01H/jobs
Content-Type: application/json

{ "type": "pipeline", "source_id": "src_01H",
  "settings": { "clip_count": 4, "target_duration_ms": 60000,
                 "language": "auto", "profile": "low-resource",
                 "export_profile": "vertical_1080" } }

202 Accepted
{ "job_id": "job_01H", "status": "queued", "links": {"events": "/api/v1/events"} }
```

**SSE stream:**
```http
GET /api/v1/events
Accept: text/event-stream

event: job_progress
data: {"job_id":"job_01H","stage":"transcribe","stage_index":4,"stage_total":16,"pct":25.0,"step":41,"steps":180,"message":"Transcribing 41 of 180 segments"}

event: job_waiting_memory
data: {"job_id":"job_01H","available_bytes":640000000,"required_bytes":1900000000,"message":"Not enough free memory to start transcription...","retry_after_s":15}

event: job_completed
data: {"job_id":"job_01H","clips_created":4}
```

**EDL write:**
```http
PUT /api/v1/clips/clip_01H/edl
{ "expected_version": 7, "document": { ... } }

201 Created
{ "edl_version": 8, "parent_version": 7, "validation": "ok", "re_render_required": true }
```

Conflict on `expected_version` → `409` with the current version (optimistic concurrency).

## 4. Event catalog (SSE)

| Event | When | Payload highlights |
| --- | --- | --- |
| `job_queued` | Enqueued | job id, position |
| `job_progress` | Stage progress | stage, index/total, pct, step, message |
| `job_stage_completed` | Checkpoint | stage, duration_ms, artifact ids |
| `job_waiting_memory` | Preflight refusal | available/required bytes, message, retry_after |
| `job_warning` | Degradation | code, message (e.g. `ai_degraded`, `center_crop_fallback`) |
| `job_failed` | Terminal failure | code, message, failed stage |
| `job_cancelled` | Cancelled | reason |
| `job_completed` | Success | counts, artifact ids |
| `system.resources` | Periodic (low frequency) | available memory/disk, resident models |
| `heartbeat` | ~15 s | keep-alive |

**Transport rules:** `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`, heartbeat to detect dead connections, `id:` set to the last event id so `Last-Event-ID` resumes. Client auto-reconnects and re-syncs from `GET /jobs/{id}` (DB is the source of truth).

## 5. Error contract

```jsonc
{
  "error": {
    "code": "MEMORY_UNAVAILABLE",
    "message": "Not enough free memory to start transcription.",
    "detail": "Available 640 MB · required ~1.9 GB (includes 1.5 GB safety reserve).",
    "hint": "Close other applications, then choose Retry.",
    "stage": "transcribe",
    "job_id": "job_01H",
    "retryable": true,
    "trace_id": "…"
  }
}
```

| HTTP | Codes (examples) |
| --- | --- |
| 400 | `INVALID_URL`, `INVALID_SETTINGS` |
| 404 | `PROJECT_NOT_FOUND`, `JOB_NOT_FOUND`, `CLIP_NOT_FOUND` |
| 409 | `EDL_VERSION_CONFLICT`, `SOURCE_CHANGED` |
| 413 | `UPLOAD_TOO_LARGE` |
| 422 | `VALIDATION_ERROR` (field details) |
| 503 | `OLLAMA_UNREACHABLE`, `MEMORY_UNAVAILABLE`, `QUEUE_FULL` |
| 500 | `INTERNAL_ERROR` (trace id; details only in logs) |

Full taxonomy and recovery guidance: [ERROR_HANDLING.md](ERROR_HANDLING.md).

## 6. Validation and limits

- URL input: scheme/host allow-list, DNS resolution checks, no private/loopback targets (SSRF).
- Upload: size cap, extension/MIME allow-list, streamed to disk (never buffered in memory).
- EDL writes: full V1–V16 validation ([EDL_SPECIFICATION.md](EDL_SPECIFICATION.md)).
- Settings writes: typed ranges; unknown keys rejected.
- File streaming endpoints: resolve within workspace; reject traversal.

## 7. Acceptance criteria

- [ ] Every endpoint has request/response DTOs and a contract test.
- [ ] SSE survives client reconnect and replays current state.
- [ ] `waiting_memory` reaches the UI with a human-readable explanation.
- [ ] Error responses always follow the envelope shape.
- [ ] Uploads stream to disk; no endpoint buffers a whole video in memory.
- [ ] Service binds to `127.0.0.1` by default.

## 8. Future improvements

REST→version bump policy when breaking changes land · WebSocket for bidirectional editor collaboration · CSRF token if a non-loopback bind is ever approved (would require an ADR).
