# Project Status

`Last updated: 2026-12-01` - **Updated by: P3-01**

## Current state

| Field | Value |
| --- | --- |
| **Phase** | **Phase 2 complete. Phase 3 transcription adapter verification in progress.** |
| **Milestone** | M1 and Phase 2 exit verified: CRUD, both acquisition paths, inspection, audio, preview proxy, registry, ingestion UI and hostile-media controls |
| **Progress** | Phases 0, 1 and 2 complete; 35 of 128 tasks done (27.3%); P2-01 through P2-10 counted done |
| **Runnable software** | Foundation and explicit queued ingestion stages verified for upload and controlled YouTube sources; live YouTube availability remains unverified |
| **Repository** | Local checkpoints on main; no remote push |
| **Current task** | P3-01 blocked on live inference preflight |

## Next task

**Resume P3-01 verification.** The local multilingual base model is installed with owner approval. The live smoke check stopped before model load. Available physical memory was 1,064,529,920 bytes and Ollama residency was unknown. With default settings the adapter needs 2 GiB available in both physical and commit memory, including the system reserve. Free host memory and make the configured Ollama residency endpoint available with an empty model list, then rerun the opt-in test documented in the processing pipeline.

The P3-01 checkpoint passed `scripts/check.ps1` with 554 backend tests passing, one opt-in inference test skipped, 41 frontend tests and 5 browser tests passing. Running the adapter tests separately with live inference enabled reproduced the preflight refusal. A spawned test child verified the thread cap. Speech quality, timestamp accuracy, processing time and peak memory remain unmeasured.

## P2-10 and Phase 2 finalization (2026-12-01)

- Added hostile-media coverage for traversal and drive-style upload names, Windows ADS rejection, and signature-valid malformed MP4s. Generated source names prevent filename path selection; rejected inputs leave no partial source, derived artifact, scratch file or database source row. Malformed containers preserved as source receipts fail bounded inspection and cannot advance to audio/proxy work; source bytes remain unchanged.
- Reverified existing defenses for extension/MIME/signature mismatch, empty/truncated containers, declared/chunked oversize bodies, forged lengths, disk-floor refusal, path/UNC/ADS/device names, junctions/hard links, SSRF/redirect/rebinding, fixed FFmpeg argv, cancellation cleanup, foreign Host/Origin and import authorization acknowledgement. Application/worker scan found no `shell=True` or `os.system`.
- **PASS: 189 security tests. PASS: `scripts/check.ps1`** with dependency check, Ruff lint/format (155 files), strict mypy (89 source files), **553 pytest tests**, generated-type freshness, ESLint, TypeScript, **41 Vitest tests**, production build and **5 Playwright tests**.
- Phase 2 exit is verified by guarded upload and controlled YouTube acquisition plus source-kind-independent metadata, normalized-audio and proxy stages. These are explicit jobs rather than an automatic pipeline. Live YouTube provider availability, long-media performance and proxy/audio quality on representative owner media remain unverified. No dependencies, migrations, models, source files or purge safeguards changed. Phase 3 is authorized but not started; Phase 4 remains gated.

## P2-09 finalization (2026-12-01)

- Verified the existing toolchain without dependency installation, tool reinstall, model download or package change. The clean starting checkpoint was `502834c`. **No backend change**; this task is frontend-only.
- Added the New Project page at `/projects/new` (UI_UX page inventory #2) with a sidebar entry and dashboard quick action. Both source paths are reachable: YouTube URL (authorization notice rendered beside the submission controls, mandatory acknowledgement checkbox, current notice version from `GET /source-import/authorization` with generated-constant fallback) and local upload (extension allow-list `.mp4/.mov/.avi/.mkv/.webm`, explicit extension-derived `Content-Type`, raw-body POST with `?filename=`).
- Extended the API client: `ApiError` now carries `code`, `hint`, `retryable`, `detail` and `trace_id` from the error envelope; added `createProject`, `importAuthorization`, `submitYoutubeImport`, `uploadSource`, `jobStatus` and `cancelJob`. `src/lib/api.ts` remains the only module calling `fetch`.
- Inline validation: pure validators for name (1–200, no control characters), HTTPS YouTube URL, file type/emptiness, duration (30–90 s, default 60) and clip count (1–10, default 4), plus language/AI-profile/export-profile selects. Server 422 `detail` locations (`body.name`, `body.url`, `body.authorized`, `body.notice_version`, `query.filename`) and transport codes (`INVALID_URL`, `SSRF_BLOCKED`, `UPLOAD_INVALID`, `UPLOAD_TOO_LARGE`, `SOURCE_FORMAT_UNSUPPORTED`) map to field-level `role="alert"` messages; unmapped failures render a code/message/hint alert panel. If project creation succeeds but source submission fails, retry resubmits only the source.
- **Settings are not persisted.** `POST /projects` accepts only `{name}`; the page collects and validates clip settings but stores nothing (session display on the success panel only). Recorded as **Q-25** in OPEN_QUESTIONS — not silently decided.
- **PASS: scripts/check.ps1**: dependency check, Ruff lint/format, strict mypy (89 source files), **548 pytest tests**, generated-type freshness, ESLint, TypeScript, **41 Vitest tests**, production build and **5 Playwright tests**. Playwright covers both paths end-to-end against the live API: empty-submit inline errors on both source types, a real 16-byte `ftyp` MP4 upload → 201 success panel, and an acknowledged `youtu.be` submission → 202 queued import job.
- No migration, dependency, model download or remote push. Source media and purge safeguards untouched. Hostile media tests (P2-10) are next; Phase 2 exit verification follows P2-10.

## P2-08 finalization (2026-12-01)

- Verified the existing toolchain without dependency installation, tool reinstall, model download or package change. The clean starting checkpoint was `095a3bc`.
- Added a pure `app/domain/retention.py` classifier mapping workspace-relative paths onto `protected`/`regenerable`/`user_output`/`scratch`/`logs`, mirroring `Workspace` component rules. Any `sources` component is protected (checked first); invalid/unknown/hostile shapes (absolute, UNC, drive, ADS, device names, `..`, overlong) return `None` and are never deletable. Classification is computed at read time from the validated path, so no stored class can drift.
- Added read-only `GET /api/v1/projects/{project_id}/artifacts` returning sources (always `protected`; the adapter refuses any source outside the sources container), registered artifacts with computed `retention_class` (null when unclassifiable), per-class `count`/`size_bytes` totals and the effective `ARTIFACT_TTL_DAYS` (default 30). Missing projects return 404; invalid IDs 422.
- Added `verify_registered_artifacts` to worker startup: logs registered artifacts that are missing or have invalid/junctioned paths; **never deletes anything**. Physical pruning/TTL cleanup remains P8-05; `ARTIFACT_TTL_DAYS` is configuration only until then.
- **No migration.** Retention classes are path-derived at read time, so there is nothing to store or backfill; existing databases work unchanged.
- Q-13 (artifact TTL default) recorded as **PROPOSED `ARTIFACT_TTL_DAYS=30`** in [OPEN_QUESTIONS](OPEN_QUESTIONS.md) — not silently closed; cleanup UX remains undecided.
- **PASS: scripts/check.ps1**: dependency check, Ruff lint/format, strict mypy (89 source files), **548 pytest tests**, generated-type freshness, ESLint, TypeScript, **6 Vitest tests**, production build and **2 Playwright tests**. The added tests cover classification matrices and hostile paths, source/derived contract flows, registry persistence across restart, TTL reporting, purge row-vs-file behavior, missing/invalid/junction startup verification and config bounds.
- Existing installations require **no new migration** for P2-08. Sources, models and metadata-only purge safeguards are preserved; nothing is auto-deleted. Ingestion UI (P2-09) and hostile-media suites (P2-10) remain later tasks. No automatic pipeline chaining, remote push or P2-09 implementation in this checkpoint. Continuous owner authorization covers P2-09 next.

## P2-07 finalization (2026-12-01)

- Verified the existing toolchain without dependency installation, tool reinstall, model download or package change. The clean starting checkpoint was `ecf0d19`.
- Added `POST /api/v1/sources/{id}/proxy` (202 queued) and `GET /api/v1/sources/{id}/proxy` (typed registered artifact metadata), shared job status/cancel support for `generate_proxy` and a sequential worker handler. Completed inspection with matching source hash is required; callers cannot supply paths/options/filters. Pending duplicates share one bounded-queue job.
- The versioned profile computes even output dimensions from rotation-aware inspected display dimensions without upscaling: shorter side targets 480, longer side capped by `PREVIEW_HEIGHT` (default 854), aspect preserved. CPU `libx264` ultrafast/CRF 28, `yuv420p`, `+faststart`, optional first audio as AAC, stripped metadata/chapters. These are approved encoder defaults, not benchmarks.
- Source hash/size checks bracket generation and cache validation. A source/profile key, registered metadata, confined derived path, full file hash/size, exact expected dimensions and probed duration within 1000 ms of the source are required for reuse. A valid hit never invokes FFmpeg. Damaged/missing/obsolete cache regenerates to a new unique derived file without overwriting earlier media.
- The isolated CPU child uses configured thread caps, fixed argv, no shell/network protocols, bounded probing/allocations/stderr, whole-operation timeout and disk/output limits (output sanity-bound at twice the source size plus slack). Failure/cancellation reaps the child and removes only this invocation's partial/unregistered output. **No migration was required**; migration 007's `cache_key`/`metadata_json` columns are reused with `kind='preview'` and `stage='generate_proxy'`. Registration, `proxy_ready` event and numeric stage-2 checkpoint serialize with cancellation and deletion under live-owner/source guards.
- **PASS: scripts/check.ps1**: dependency check, Ruff lint/format (143 files), strict mypy (82 source files), **479 pytest tests**, generated-type freshness, ESLint, TypeScript, **6 Vitest tests**, production build and **2 Playwright tests**. The 46 added focused tests cover real encode/playability decode, landscape/portrait/small dimensions and no-upscale, cache reuse/repair, restart/purge, bounded concurrent admission, publication lease/cancel/hash guards, cleanup, child limits/reaping, unsafe paths/junctions and config/cache-key/dimension units.
- Existing installations require **no new migration** for P2-07. Sources, models and metadata-only purge safeguards are preserved. Long-media encode speed and proxy visual quality remain unbenchmarked. Editor scrubbing consumption, source-artifact registry/retention, ingestion UI and hostile-media suites remain later tasks. No automatic pipeline chaining, remote push or P2-08 implementation in this checkpoint. Continuous owner authorization covers P2-08 next.

## P2-06 finalization (2026-12-01)

- Verified the existing Python 3.11.9 venv, Node 22.23.1/npm 10.9.8, FFmpeg 9.0.1, Git index access and execution of scripts/check.ps1 with scoped approval. The clean starting checkpoint was `484c068`. No dependency installation, tool reinstall, model download or package change.
- Added `POST /api/v1/sources/{id}/audio` (202 queued) and `GET /api/v1/sources/{id}/audio` (typed registered artifact metadata), shared job status/cancel support and a sequential `extract_audio` worker handler. Completed inspection and a real audio stream are required; callers cannot supply paths/options/filters. Pending duplicates share one bounded-queue job.
- The versioned ASR profile selects the lowest-index audio stream, downmixes to mono, applies single-pass FFmpeg loudness normalization and writes 16 kHz signed 16-bit PCM WAV. Silent audio stays silent; video without audio fails explicitly. Real generated tone output measured approximately −23 LUFS in the verification test; this is not an ASR-quality or performance benchmark.
- Source hash/size checks bracket extraction and cache validation. A source/profile/stream key, registered metadata, confined path, full PCM chunk validation and output hash/size are required for reuse. A valid hit never invokes FFmpeg. Damaged/missing/obsolete cache regenerates to a new unique derived file without overwriting earlier media.
- The isolated CPU child uses configured thread caps, fixed argv, no shell/network protocols, bounded probing/allocations/stderr, whole-operation timeout and disk/output limits. Failure/cancellation reaps the child and removes only this invocation's partial/unregistered output. Migration `007_audio_artifacts` preserves existing rows and adds nullable indexed input keys and versioned audio metadata. Registration, result event and numeric stage-2 checkpoint serialize with cancellation and deletion under live-owner/source guards.
- **PASS: scripts/check.ps1**: dependency check, Ruff lint/format (131 files), strict mypy (74 source files), **433 pytest tests**, generated-type freshness, ESLint, TypeScript, **6 Vitest tests**, production build and **2 Playwright tests**. The 34 added focused tests cover real extraction/loudness/silence, cache reuse/repair, restart/purge, bounded concurrent admission, publication lease/cancel/hash guards, cleanup, child limits/reaping, unsafe paths/junctions and migration/FK preservation.
- Existing installations require explicit migration 007 with API/worker stopped; see [SETUP](development/SETUP.md#existing-installation-schema-update). Sources, models and metadata-only purge safeguards are preserved. RIFF overflow is refused; long-media speed/peak memory and ASR quality remain unbenchmarked. Crash-gap unreferenced derived files and generalized retention remain documented for later work. No automatic pipeline chaining, proxy generation, remote push or P2-07 work. Stop for owner `/resume`.

## P2-05 finalization (2026-12-01)

- Verified existing Python 3.11.9, Node 22.23.1 and FFmpeg/FFprobe 9.0.1. No dependency installation, tool reinstall, model download or package change.
- Added `POST /api/v1/sources/{id}/inspect` (202 queued) and `GET /api/v1/sources/{id}` (typed receipt/metadata/status). Duplicate pending submissions share a job; existing queue limits, status/cancel endpoints and deletion guards apply. Upload/YouTube acquisition do not automatically trigger inspection.
- The standalone `inspect_source` worker handler launches fixed list-form FFprobe argv without a shell. It enforces source path/reparse checks, local file protocol and container restrictions, disabled MOV external references, bounded probing/output, cancellation and timeout/reaping. The deadline covers before/after source hashing and probing; no source is rewritten or removed.
- Migration `006_source_metadata` preserves existing jobs/uploads/import associations and adds nullable fact columns, versioned metadata JSON and inspection-job association. Valid facts persist only for the current live worker lease with no cancellation and matching source hash. Failure/status reporting uses registered redacted errors.
- Persisted facts include duration and its provenance, coded dimensions/rotation, video codec, reported average rate (rational and float), all audio codecs/sample rates/channels/reported layouts, source SHA-256, probe time and version. Unknown rates/layouts remain null; silent video has no audio streams. No full-file decoding/playability guarantee is claimed.
- **PASS: scripts/check.ps1**: dependency check, Ruff lint/format (116 files), strict mypy (66 source files), **399 pytest tests**, generated-type freshness, ESLint, TypeScript, **6 Vitest tests**, production build and **2 Playwright tests**.
- Actual generated MP4 with stereo AAC, silent MP4 and Matroska are inspected with the real existing FFprobe tool. API → queue → worker → facts → restart/purge, source-byte preservation, invalid media, timeout/output limits, active/queued cancellation and child reaping, unsafe paths/junctions, duplicate submissions, stale lease/hash guards, migration preservation and FK integrity are verified.
- Metadata JSON is stored in SQLite; no sidecar is written into protected sources. Audio extraction, proxy creation, automatic pipeline chaining and source artifact retention remain later tasks. No new benchmark or encoder capability claim.
- Existing installations need migration 006 with API/worker stopped; see [SETUP](development/SETUP.md#existing-installation-schema-update). Original media, existing purge safeguards and models are preserved. No remote push or P2-06 work. Stop for owner `/resume`.

## P2-04 finalization (2026-12-01)

- Owner explicitly approved adding/installing `yt-dlp==2026.11.23`. It was installed into the existing Python 3.11.9 venv; pip check passed. No tool reinstalls, optional components, model downloads or dependency upgrades.
- Implemented acknowledged JSON YouTube submissions at the source route, durable bounded queue input, minimal import job status/cancel endpoints, and the standalone `ingest_youtube` worker handler. A fixed hidden Python child receives bounded typed stdin; source URL/options never become shell commands.
- The real pinned extractor uses guarded GET/POST/HEAD requests with no stock request-director fallback. Only explicit YouTube API and HTTPS Google Video hosts extend the entry-host policy; DNS/public-IP/peer/TLS/redirect checks remain enforced. The application streams the selected direct combined MP4/WebM itself; yt-dlp never downloads files or invokes an external downloader.
- Explicit boolean permission acknowledgement, notice version and timestamp persist before queueing. The notice is served by the API and displayed on the dashboard using generated constants. Full import controls remain P2-09.
- Migration `005_source_import_jobs` preserves old jobs/uploads and associates one source with each import job. Publication rechecks the active worker lease and cancellation; recovery verifies the already published source hash before reuse. Cancellation reaps the child and removes only its generated scratch name. Metadata-only purge still preserves source files.
- **PASS: scripts/check.ps1**, rerun after the final child-environment fix: dependency check, Ruff lint/format (100 files), strict mypy (58 source files), **355 pytest tests**, generated-type freshness, ESLint, TypeScript, **6 Vitest tests**, production build and **2 Playwright tests**, including the visible permissions notice.
- Positive integration tests exercise API → durable job → worker → real isolated child → actual pinned yt-dlp extractor → guarded controlled responses → published source → completion/purge. Cancellation tests reap a real waiting child and preserve unrelated scratch; stale/cancelled leases, URL/CDN/POST controls, source reuse and migration/FK integrity are tested. No external source-network request was used; **live YouTube availability is unverified**.
- Baseline supports public individual videos exposing a direct combined MP4/WebM audio/video stream. Live, authenticated, DRM, adaptive-only, HLS/DASH and JS/signature/PO-token-dependent sources fail clearly. No ffprobe validation or full-pipeline completion is claimed by a completed acquisition job.
- Final review found Windows caches created under a literal `%SystemDrive%` because the child's reduced environment omitted native Windows path variables. Corrected the explicit environment allow-list, added a regression assertion, archived only those verified test-generated caches under ignored `data/verification/p2-04-windows-cache`, and reran all gates; no stray path returned.
- Existing installations need migration 005 with API/worker stopped; see [SETUP](development/SETUP.md#existing-installation-schema-update). Existing source media, purge safeguards and models are preserved. No remote push or P2-05 work. Stop for owner `/resume`.

## P2-03 finalization (2026-12-01)

- Implemented a reusable internal source URL client with strict exact-host/port syntax validation, all-answer public-IP checks, direct numeric-address pinning and connected-peer verification. HTTPS retains default certificate verification and the original hostname for SNI; HTTP Host also remains original.
- Redirects are manually validated at every hop, including new DNS checks for same-host redirects; five-redirect cap and HTTPS downgrade refusal. Bodies use bounded reads and the configured byte cap; a shared deadline and socket-shutdown watchdog cover trickling peers. DNS capacity is bounded to one pending native resolver call.
- **PASS: 123 focused security/integration tests**, including real local HTTP/TLS: second DNS lookup forbidden at connect, mixed-address refusal, DNS rebinding, private/link-local/loopback/IPv6 cases, metadata redirects, ignored proxy environment, SNI, certificate trust/hostname mismatch, caps, cleanup and timeout.
- **PASS: scripts/check.ps1**: dependency check, Ruff lint/format (85 files), strict mypy (50 source files), **313 pytest tests**, generated-type freshness, ESLint, TypeScript, **6 Vitest tests**, production build and **2 Playwright tests**. The initial focused run exposed a post-EOF socket update; it was corrected before these passing runs.
- Tests use controlled responses and local servers with test-only socket routing; no external source requests or models. Public TLS test fixtures are isolated to injected test trust, never installed in the OS trust store. No dependencies or migrations added; source media and existing purge safeguards are unchanged.
- P2-03 adds no URL-import endpoint or downloader. P2-04 must protect every yt-dlp/extractor/page/manifest/segment/media request with equivalent validation and pinning; preflight alone is insufficient. Current exact entry-host policy and native DNS timeout limitations are documented in [SECURITY](technical/SECURITY.md#p2-03-implemented-request-boundary) and [OPEN_QUESTIONS](OPEN_QUESTIONS.md).
- No remote push or P2-04 work. Stop for owner `/resume`.

## P2-02 finalization (2026-12-01)

- Implemented raw-body `POST /api/v1/projects/{id}/sources?filename=` with extension/MIME/signature agreement, independently counted streamed-byte limits and disk-floor checks. Writes are bounded to 64 KiB; signature storage is bounded to 4096 bytes; SHA-256 is incremental.
- Exclusive scratch files are cleaned on validation/stream failure, disconnect and cancellation. Generated source names are published without replacing existing files; normal source writes remain forbidden. Final publication and receipt insertion serialize with project deletion. Purge remains confirmed, metadata-only and source-preserving.
- Added forward-only migration `004_uploaded_sources` for durable upload receipts. Upgrade from the P2-01 schema and preservation of existing project data are tested. Existing installations need an explicit migration with API/worker stopped; see [SETUP](development/SETUP.md#existing-installation-schema-update).
- **PASS: scripts/check.ps1**: dependency check, Ruff lint/format (77 files), strict mypy (46 source files), **190 pytest tests**, generated-type freshness, ESLint, TypeScript, **6 Vitest tests**, production build and **2 Playwright tests** using installed Edge.
- **PASS: real loopback HTTP smoke** with a generated 64x64 MP4: chunked upload, stored SHA-256, independent ffprobe, chunked oversize 413, empty scratch, confirmation-gated metadata purge, preserved source and foreign-key integrity. Local/ignored script: `data/verification/p2-02-http-smoke.py`; verification server stopped.
- Signature checks do not establish decodability or video metadata; P2-05 owns ffprobe integration. A rare interruption between filesystem publication and DB commit can leave a complete unreferenced source, which is preserved. Cross-resource crash reconciliation, source artifact retention and UI remain later work.
- No new dependencies, tool reinstalls, model downloads, heavy-stage work or remote push. P2-03 has not begun.

## P2-01 finalization (2026-12-01)

### Resume access recheck

The earlier blockers were execution-context restrictions, not broken tool installations. Approved execution outside the sandbox verified the existing Python 3.11.9 backend venv, Node 22.23.1 and npm 10.9.8. A unique Git metadata create/remove probe passed, and the reviewed `scripts/check.ps1` executed without changing script policy or ACLs. No tools were reinstalled, dependencies changed or models downloaded.

- Regenerated `frontend/src/lib/generated.ts` from Pydantic, resolving the only failure in the initial gate run (151 passed, one stale-types failure).
- **PASS: `scripts/check.ps1`**: pip dependency check, Ruff lint/format (66 files), strict mypy (39 source files), **152 pytest tests**, generated-type freshness, ESLint, TypeScript, **6 Vitest tests**, production build and **2 Playwright E2E tests** using installed Edge.
- API contracts verify create/list/detail/rename, validation, bounded pagination, restart persistence, hidden-by-default soft deletion and exact-ID-confirmed purge. Integration tests verify pending-job/live-lease guards, atomic enqueue/delete serialization, refusal to retry deleted projects, dependent-row cleanup, foreign-key integrity and source preservation.
- Purge removes database metadata only, requires prior soft deletion and exact ID confirmation, and never deletes disk files or reclaims disk space. Settings writes, ingestion and project UI remain later tasks.
- Existing P2-01 implementation and uncommitted work were preserved. Only generated contracts needed updating to pass the gates; no implementation recreation, migration or dependency change was needed.
- Runtime, script-execution and Git-access blockers are resolved through approved execution in this session. Local commit is authorized; no remote push. P2-02 has not begun.

## Owner decisions recorded

- Phase 0 approved; Phase 1 explicitly authorized on 2026-11-26.
- Phase 1 completion approved and Phase 2 explicitly authorized on 2026-12-01; exactly one task per session with local commit and `/resume` checkpoint.
- Continuous execution of P2-07 through P2-10 authorized on 2026-12-01: implement, test, verify, document and commit each task individually without stopping between tasks; perform Phase 2 exit verification; no remote push, model downloads, source deletion or Phase 3 start.
- ADR-010 approved: one heavy stage at a time, CPU-first, live memory gating; numeric thresholds/model choices remain benchmark-dependent.
- Facebook and YouTube metadata generation remain in the MVP; automatic posting/scheduling remain excluded (Q-09 closed).
- Hardware diagnostics implemented early. Existing models preserved; no model downloads/deletions.
- Local Git checkpoints authorized; remote pushes were not performed.

## Implemented foundation

- Pinned dependency/configuration baseline, ignore rules and local Git history.
- FastAPI composition root, typed settings, loopback host/origin/header controls and uniform error envelope/registry.
- Explicit Alembic migrations, per-connection WAL/FKs and startup integrity/schema verification.
- Persistent job states/events, bounded enqueue, atomic global claim, ownership/heartbeat leases and orphan recovery.
- Windows worker lock, cooperative shutdown, scratch cleanup and explicit refusal of unsupported pipeline work.
- Vite/React/TypeScript/Tailwind/shadcn-style shell, router, generated boundary types, TanStack Query and Zustand.
- Real Windows diagnostics, persisted snapshots, live memory/disk/queue/resident-model bar and diagnostics page.
- Durable SSE snapshots/replay; FastAPI static serving with safe Windows SPA fallback.
- Windows setup/start/doctor/check commands and confined storage/project layout with source-write protection.

## Verification evidence

| Check | Actual result |
| --- | --- |
| `scripts/check.ps1` | PASS: dependency check, Ruff lint/format, strict mypy, pytest, generated-type freshness, ESLint, tsc, Vitest, production build and Playwright E2E |
| Backend | **128 tests passed**; no GPU/model/inference dependency in the test suite |
| Frontend | **6 Vitest tests and 2 Playwright E2E tests passed**; one worker each; installed Edge |
| Clean source | Fresh venv + npm ci + default setup verified; final source also passes all gates, including Playwright, using those fresh dependencies |
| Windows filesystem | Real junction and hard-link escape/write tests pass; source fixtures survive TTL/startup/shutdown cleanup |
| Worker | Competing claims, lease ownership, late-expiring orphan recovery, heartbeat, lock exclusion and shutdown verified |
| Real HTTP | API/worker supervisor, health, native diagnostics, SPA navigation and SSE frame verified |
| Vite development | Local-origin proxy request succeeds; foreign origin rejected; Vite stopped before production browser checks |
| Production browser | Installed Edge rendered dashboard and real diagnostics from FastAPI without Vite; screenshots inspected; resource bar stays visible on a long page |
| Shutdown | Verification API/worker processes stopped; lock released and scratch empty |

Browser evidence is local/ignored under `data/verification/browser/` (`dashboard.png`, `diagnostics-final.png`). Clean-source verification data is ignored under `data/verification/phase1-clean/`.

## Closure recheck

The previous interruption was in the post-test count/process-cleanup audit. Its short 0.5-second connection probe to stopped test port 18765 raised `TimeoutError`; this was not an application failure. A 3-second probe returns `ConnectionRefusedError`, and Windows process/listener checks confirm no project API, worker, Playwright or verification-browser processes remain. The previous session subsequently completed local checkpoint `7989bad` (2026-11-26T22:19:42+08:00).

This finalization verified all 14 acceptance-criteria rows against existing implementation/test evidence (see [TASKS](TASKS.md)), confirmed 82 runtime/test/tooling files exactly match the final clean-source archive, and reran 25 focused worker/SSE/storage tests: all passed. No runtime code changed after the successful full gates. No dependency installation or clean setup was repeated. The total is 128 backlog entries (120 phased tasks plus 8 future items); 25 are done (11 Phase 0 + 14 Phase 1). No Phase 1 application blocker remains; the existing tooling warnings and benchmark-dependent limits below remain recorded.

## Verified hardware and toolchain

| Item | Observed value |
| --- | --- |
| CPU | AMD Ryzen 5 5500U, 6 physical cores / 12 logical threads |
| RAM | 8 GB installed; 7,866,085,376 usable bytes (~7.3 GiB); availability varies with other apps |
| GPU | AMD Radeon(TM) integrated graphics; no CUDA or separate physical VRAM |
| GPU allocations | DXGI reports 519,634,944 reserved bytes and 3,933,042,688 shared-capacity bytes; neither establishes dedicated VRAM |
| Python | 3.11.9; isolated backend/venv |
| Node/npm/Git | Installed and used for clean setup/build/checkpoints |
| FFmpeg | 9.0.1 full build; libass present; tiny CPU libx264 encode verified |
| Ollama | 0.40.16 reachable; existing qwen3:8b and qwen3-coder:latest inventoried; no resident models during verification |
| Models | Qwen3 1.7B not installed; 8B/coder cannot be configured as defaults; existing model files preserved |

These are detected observations/capability checks, **not pipeline performance benchmarks**. No benchmark defaults were locked.

## Known limits and pending decisions

- Raw upload and standalone guarded public direct-stream YouTube acquisition are implemented; live provider availability is unverified. Read-only source metadata inspection, normalized audio extraction and 480p preview proxy generation are available as explicit queued steps. Transcription, AI selection, rendering and editor workflows remain later work. The worker has acquisition/inspection/audio/proxy handlers but no full-pipeline orchestrator and never fabricates completion.
- Stage memory estimates, model choices, encoder settings and pipeline performance remain unbenchmarked. Hardware encoders remain present-but-unverified.
- Page-file capacity and current shared-GPU usage are unknown (null), distinct from commit limit and shared capacity. Integrated classification uses the detected adapter model; unknown adapters remain unclassified.
- Starlette TestClient emits an httpx deprecation warning; npm notes ESLint 9 is unsupported upstream. Current pinned combinations pass gates; follow-ups are in OPEN_QUESTIONS.
- License, detector choice, caption/model quality and other future decisions remain in [OPEN_QUESTIONS](OPEN_QUESTIONS.md).
- Qwen3 1.7B installation is a manual Phase 4 preflight, never automatic. The P2-04 yt-dlp pin was explicitly approved and installed; no optional components or models were downloaded.

## Workspace preservation

The user theme settings were not edited by development commands. A separate `.vscode/settings.json` addition (`python.terminal.useEnvFile`) appeared during the session; it is preserved and excluded from the development checkpoints. Runtime data, local .env, dependencies and browser profiles are ignored.

## Change history

| Date | Change |
| --- | --- |
| 2026-11-26 | Phase 0 documentation completed and hardware baseline corrected |
| 2026-11-26 | Owner approved Phase 1/ADR-010; P1-01 through P1-14 implemented and checkpointed |
| 2026-11-26 | Clean setup, final gates, real diagnostics/HTTP/SSE/browser and shutdown checks passed; stopped before Phase 2 |
| 2026-11-26 | Finalization audit reconciled timeout/interruption, task counts, exact verified source and process cleanup; 25 targeted tests passed; documentation-only closure checkpoint |
