# Changelog

All notable changes to the ClipForge AI project are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) conventions.
Version numbers are assigned starting at `0.1.0` with the first runnable build.

**Phases 0–2 are complete and verified. Phase 3 began with P3-01.** Source acquisition, explicit read-only metadata inspection, cached audio extraction, cached 480p preview proxy, artifact registry, New Project UI and hostile-media controls are implemented. Live YouTube availability remains unverified.

## [Unreleased]

### P3-01 in progress

- Added a worker-side Faster-Whisper 1.2.1 adapter for registered audio artifacts, with offline CPU INT8 inference, bounded audio windows and configurable threads. The subprocess contract has automated coverage. The live model check stopped at resource preflight.

### Added and verified - Phase 2 (P2-10 and phase exit, 2026-12-01)

- Hostile-media tests for traversal/drive-style upload names, Windows ADS rejection and signature-valid malformed MP4 input. Generated source paths remain confined; rejected/malformed media leave no partial or downstream audio/proxy artifact and preserve source bytes.
- Completed the Phase 2 security checklist for implemented boundaries. Existing coverage verifies oversize/chunked/forged-length uploads, disk floor, signatures, junction/hard-link paths, SSRF/rebinding, fixed child argv, Host/Origin and import authorization.
- Full exit gates passed: 189 security tests; 553 backend, 41 frontend and 5 Playwright tests; dependency/lint/format/type/generated-contract/build checks. No dependency, migration or model changes. Phase 3 not started.

### Added and verified - Phase 2 (P2-09, 2026-12-01)

- New Project page at `/projects/new` (sidebar entry + dashboard CTA) with both source paths: acknowledged YouTube URL import (authorization notice beside the controls, mandatory acknowledgement, current notice version) and local file upload (extension allow-list, extension-derived Content-Type, raw-body POST with `?filename=`).
- API client extended with `createProject`, `importAuthorization`, `submitYoutubeImport`, `uploadSource`, `job status/cancel`; `ApiError` now carries `code`, `hint`, `retryable`, `detail` and `trace_id` for inline rendering. Server 422 detail locations and transport error codes map to field-level alerts; unmapped failures show a code/message/hint panel. Failed source submission after project creation retries only the source.
- Client-side validation for name, HTTPS YouTube URL, file type/emptiness, duration (30–90 s default 60) and clip count (1–10 default 4) plus language/AI-profile/export-profile selects. Settings are collected but not persisted (no settings-write API); recorded as Q-25.
- Full scripts/check.ps1 passed: 548 backend, 41 frontend and 5 browser tests, lint/format/types/contracts/build/dependency checks. Playwright exercises both paths end-to-end against the live API (real MP4 upload → 201; acknowledged YouTube URL → 202 queued) and inline validation on empty submit. No backend change, migration, dependency or model download. Stop before P2-10.

### Added and verified - Phase 2 (P2-08, 2026-12-01)

- Pure path-based retention classifier (`RetentionClass`/`retention_class()`) mapping workspace-relative paths onto protected/regenerable/user_output/scratch/logs; any `sources` component is protected and hostile/unknown paths are never deletable. Classes are computed at read time, so no stored value can drift.
- Read-only `GET /api/v1/projects/{id}/artifacts` registry: sources always `protected`, artifacts with computed `retention_class` (null when unclassifiable), per-class totals and effective `ARTIFACT_TTL_DAYS` (default 30). Missing projects 404, invalid IDs 422.
- Startup `verify_registered_artifacts` logs missing/invalid/junctioned registered artifacts and never deletes anything. `ARTIFACT_TTL_DAYS` is configuration only until P8-05 pruning; Q-13 recorded as PROPOSED, not closed.
- No migration: path-derived classification needs no column or backfill. Source media and metadata-only purge safeguards preserved; no dependencies or model downloads.
- Full scripts/check.ps1 passed: 548 backend, 6 frontend and 2 browser tests, lint/format/types/contracts/build/dependency checks. Classification matrices, hostile paths, junction refusal, registry restart persistence, TTL reporting, purge row-vs-file behavior and startup verification covered. Stop before P2-09.

### Added and verified - Phase 2 (P2-06, 2026-12-01)

- Explicit queued audio extraction and artifact metadata APIs, with shared job status/cancel and a sequential FFmpeg worker handler. Produces normalized mono 16 kHz signed 16-bit PCM WAV using the existing toolchain.
- Validated and SHA-256-hashed derived artifacts; versioned source/profile/stream keys skip extraction only after file integrity checks. Missing/damaged/obsolete cache regenerates without replacing source media. Migration 007 preserves existing artifacts and adds input keys/metadata.
- Bounded CPU child, cancellation/timeout/disk controls, scratch cleanup and atomic live-owner/source/project publication guards. Source media and metadata-only purge safeguards preserved; no dependencies or model downloads.
- Full scripts/check.ps1 passed: 433 backend, 6 frontend and 2 browser tests, lint/format/types/contracts/build/dependency checks. Generated audio verifies PCM properties, loudness normalization and silence; tests cover cache repair, concurrency, lease/cancel races, child reaping and Windows path/junction safety. Stop before P2-07.

### Added and verified - Phase 2 (P2-05, 2026-12-01)

- Explicit queued source inspection and source-detail APIs, using the existing FFprobe executable in a bounded, cancellable child with no source writes.
- Migration 006 persists duration, dimensions, video codec, average frame rate and versioned audio layout/codec/sample-rate/channel metadata with source-hash/probe provenance. Unknown facts remain null; inspection does not claim full-file decodability.
- Source path/protocol/demuxer defenses, hash checks, transactional lease/cancel guards, duplicate job admission and metadata-only purge preserve source media.
- Full gates passed: 399 backend, 6 frontend and 2 browser tests, lint/format/types/contracts/build/dependency check. Real generated MP4/Matroska, API/worker persistence/restart, failure/cancel/output/time limits, child reaping, migrations and source preservation verified.
- No new dependency, model download, remote push or P2-06 work. Acquisition remains separate from inspection; audio/proxy processing and full ingestion UI remain later work. Stop for owner `/resume`.

### Added and verified - Phase 2 (P2-04, 2026-12-01)

- Owner-approved yt-dlp 2026.11.23 pin in the existing venv; no optional components, tool reinstalls or model downloads.
- Acknowledged JSON YouTube submissions create durable worker jobs with import status/cancel. The worker launches a fixed isolated child; all supported extractor/media requests use IP-pinned, validated transport. Direct combined MP4/WebM streams are hashed and published immutably with no stock downloader fallback.
- Versioned permissions notice is served by the API and displayed on the dashboard from generated constants. Migration 005 preserves existing jobs/uploads and adds source/job association with lease/cancellation guards and hash-checked recovery.
- All gates passed after final fixes: 355 backend, 6 frontend and 2 browser tests, lint/format/types/contracts/build/dependency check. A real child and actual pinned extractor process controlled YouTube responses; live YouTube availability was not tested.
- Cancelled children are reaped and their scratch removed; existing sources and purge protections remain intact. Corrected Windows child path variables and verified no stray cache path recurs.
- Public direct combined streams only: live/authenticated/DRM/adaptive-only/challenge-dependent sources fail clearly. Full import UI and media inspection remain later tasks. No remote push or P2-05 work; stop for owner `/resume`.

### Added and verified - Phase 2 (P2-03, 2026-12-01)

- Strict source URL/host/port and public-DNS validation; direct numeric IP pinning preserves TLS SNI/certificate hostname and HTTP Host. Every redirect is revalidated, with bounded hops and downgrade refusal.
- Bounded streaming, independent size caps, shared deadlines, trickle-aborting socket shutdown, and bounded DNS capacity. Source transport ignores environment proxies and does not carry cookies or follow redirects automatically.
- 123 focused security cases, including real local HTTP/TLS, verified rebinding defense, internal-address rejection, certificate/hostname failures, deadlines and cleanup. Full gates passed: 313 backend, 6 frontend and 2 browser tests, lint/format/types/contracts/build/dependencies.
- No new dependencies, migrations, model/media changes or remote push. No URL-import endpoint or yt-dlp integration yet; P2-04 must enforce the policy on all downstream requests. Stop for owner `/resume`.

### Added and verified - Phase 2 (P2-02, 2026-12-01)

- Streamed raw-body video upload with configurable size/disk limits, MIME/extension/container-signature checks, bounded writes, incremental hashing and durable receipts. No multipart dependency.
- Safe acquisition publishes only new generated source names; interrupted/invalid uploads clean scratch. Deletion/publication serialization and existing confirmation/purge/source safeguards remain intact.
- Forward-only migration 004 adds upload receipts; explicit migration is required for existing databases, with no tool reinstall.
- Full quality gates passed: 190 backend, 6 frontend and 2 browser tests, lint/format/types/contracts/build/dependencies. Real chunked HTTP upload of a generated MP4 verified SHA-256, independent ffprobe, 413, cleanup and source preservation through purge.
- No model downloads, remote push or P2-03 work. Stop for owner `/resume`.

### Added and verified - Phase 2 (P2-01, 2026-12-01)

- Project metadata create/list/detail/rename/soft delete with validated names, bounded cursor pagination and exact-ID-confirmed metadata purge. Purge requires prior soft deletion, preserves all disk files and does not reclaim disk space.
- Pending-job/live-lease deletion guards, atomic enqueue/delete serialization and refusal to retry deleted projects. No new dependency or migration.
- Regenerated API TypeScript types. Full quality gates passed: dependency check, Ruff lint/format, mypy, 152 backend tests, generated-type freshness, ESLint, TypeScript, 6 Vitest tests, production build and 2 Playwright E2E tests.
- Resolved prior runtime/Git/script access blockers through approved execution using existing tools; no reinstalls, model downloads or source-media changes. Local checkpoint authorized; no remote push. P2-02 has not begun; stop for owner `/resume`.

### Phase 1 finalization audit (2026-11-26)

- Confirmed all 14 Phase 1 acceptance criteria and 25/128 overall completed entries against the implemented/tested baseline at `7989bad`.
- Matched 82 runtime/test/tooling files to the final clean-source verification archive; retained full-gate results (128 backend, 6 Vitest, 2 Playwright). Reran 25 focused shutdown/recovery, SSE and Windows storage tests; all passed.
- Traced the final timeout to a short closed-port cleanup probe, not an application failure. Reconfirmed no orphaned project API/worker/Playwright/browser process or verification listener remains.
- Preserved the unrelated VS Code setting; closure changes are documentation only. Phase 2 remains unapproved.

### Verified - Phase 1 complete (2026-11-26)

- All P1-01 through P1-14 tasks completed; final gates passed in the working repository and clean-source environment: 128 backend tests, 6 frontend unit tests, 2 Playwright E2E tests, lint/format/types/contracts/build.
- Real API/worker startup, hardware diagnostics, SSE, development-proxy origin controls, production Edge browser render and clean shutdown verified. Screenshots visually inspected.
- Phase 2 not started; models/source media preserved; no remote pushes.

### Added - Automated browser gate

- Pinned approved Playwright tooling drives installed Edge with one worker; live navigation, resource-bar scrolling and API errors are tested against isolated runtime data. Included in check.ps1 and verified from clean source.

### Fixed - Final foundation contract review

- Unified typed API error envelopes/registry and redacted unexpected errors; bounded SSE cursor and prohibited 8B/coder default configuration.
- Vite forwards only matching local development origins; foreign origins still rejected. Resource status remains visible while long reports scroll.

### Added - Phase 1 (P1-14)

- Confined workspace/project layout; traversal, Windows device-name/ADS, junction/reparse and hard-link write defenses. Sources remain read-only; cleanup touches scratch data only.
- TTL cleanup at worker startup and scratch cleanup on shutdown, with source-preservation tests.

### Fixed - Foundation recovery

- Replacement workers now reconcile leases that expire after startup, preventing a stalled queue after an early restart.

### Added - Phase 1 (P1-13)

- Fail-fast `scripts/check.ps1` runs all backend/frontend gates, generated-contract freshness and production build. Benchmarks excluded by default.
- Default setup and all gates verified from a clean source snapshot with fresh Python/npm installations.

### Added - Phase 1 (P1-12)

- Windows setup/start/doctor scripts with explicit dependency installation, preserved local configuration, migrations, real hardware report, and API/worker supervision with bounded shutdown.
- Real startup/HTTP/SSE/shutdown smoke verified without Vite or model changes.

### Added - Phase 1 (P1-11)

- FastAPI serves the production frontend and client routes without Vite; missing assets/API/data/hidden paths stay isolated from SPA fallback. Windows separators and method rejection covered by tests.

### Added - Phase 1 (P1-10)

- SSE endpoint backed by committed SQLite job events, ordered replay, reconnect state snapshot, bounded polling and keep-alive comments. No message broker or new service.

### Added - Phase 1 (P1-09)

- Typed diagnostics/resources endpoints, startup snapshot, live memory/disk/queue/model status bar, diagnostic report and retry/error states.

### Added - Phase 1 (P1-08)

- Read-only Windows CPU/memory/DXGI/disk probes, FFmpeg capability report and bounded loopback Ollama inventory; persisted diagnostic snapshots.
- Explicit shared-versus-reserved GPU memory, unknown/unverified states, and hardware-derived profile recommendation. Real target-machine probe verified without model changes.

### Added - Phase 1 (P1-07)

- Single typed API boundary, Pydantic-to-TypeScript generator with freshness check, TanStack Query health state and Zustand navigation state.
- Network-error/abort-forwarding and UI state tests.

### Added - Phase 1 (P1-06)

- Pinned Vite/React/TypeScript frontend with Tailwind tokens, shadcn-style Radix button, client routing, accessible navigation and honest foundation empty states.
- ESLint/TypeScript/Vitest checks and production build; one test worker for low-memory development.

### Added - Phase 1 (P1-05)

- Dedicated Windows worker entrypoint, crash-released workspace lock, recovery-before-claim, periodic lease heartbeat and cooperative signal shutdown.
- Unsupported pipeline jobs fail with an explicit capability reason; no media work or fabricated completion.

### Added - Phase 1 (P1-04)

- Pure validated job transitions, persistent state events, queue admission limit, atomic global single-job claim, lease ownership/heartbeat and expired-lease checkpoint recovery.
- Real SQLite concurrency tests and exhaustive state-transition tests.

### Added - Phase 1 (P1-03)

- Forward-only Alembic foundation schema (projects/jobs/artifacts), per-connection WAL/FK verification, startup integrity/schema checks, and database-backed health.
- Migration, restart, foreign-key and corruption-preservation integration tests.

### Added - Phase 1 (P1-02)

- FastAPI factory with per-application dependency composition, typed environment settings, health endpoint, and host/origin/header controls.
- Backend validation and HTTP contract tests, root pytest/mypy configuration; real loopback HTTP smoke verified.

### Added - Phase 1 (P1-01)

- Initialized local Git repository, runtime/environment/cache ignore rules, and `.env.example` with benchmark-dependent resource settings.
- Pinned and validated the approved Phase 1 backend and test dependencies in an isolated Python 3.11 environment. No AI/media models downloaded.
- Recorded owner approval for Phase 1 and ADR-010; later phases still require approval.

### Added — Phase 0 (Planning and Documentation)

- Project documentation set: vision, goals, PRD, MVP scope, architecture, tech stack, repository structure, roadmap, task backlog, status tracker, open questions.
- Technical specifications: processing pipeline, AI engine, resource management, EDL specification, editing engine, caption engine, vision engine, rendering engine, job queue, database, API, storage, security, error handling.
- Design documentation: UI/UX principles, design system, user flows, editor workspace.
- Development documentation: setup, coding standards, testing strategy, definition of done, development workflow, troubleshooting.
- Eleven architecture decision records (`000`–`010`), including [ADR 010 — Low-resource sequential processing](docs/decisions/010-low-resource-sequential-processing.md).
- Root `AGENTS.md` with standing instructions for AI-assisted development sessions.
- Central documentation navigation page [`docs/INDEX.md`](docs/INDEX.md).

### Decisions recorded in Phase 0

- Modular monolith with a separate persistent background worker ([ADR 001](docs/decisions/001-modular-monolith.md)).
- Local-first operation with no mandatory paid AI APIs ([ADR 002](docs/decisions/002-local-first.md)).
- SQLite with WAL mode as the system of record ([ADR 003](docs/decisions/003-sqlite-database.md)).
- SQLite-backed persistent job queue ([ADR 004](docs/decisions/004-persistent-job-queue.md)).
- Direct Ollama API integration with structured JSON output ([ADR 005](docs/decisions/005-ollama-provider.md)).
- Versioned Edit Decision List as the single source of truth for edits ([ADR 006](docs/decisions/006-edit-decision-list.md)).
- Non-destructive editing; source media is never modified ([ADR 007](docs/decisions/007-non-destructive-editing.md)).
- FFmpeg as the deterministic rendering engine ([ADR 008](docs/decisions/008-ffmpeg-rendering.md)).
- Single worker executing one heavy processing stage at a time ([ADR 009](docs/decisions/009-single-worker-concurrency.md)).
- Low-resource sequential processing architecture with dynamic memory management ([ADR 010](docs/decisions/010-low-resource-sequential-processing.md)).

### Hardware baseline corrected

- Previous assumption of 32 GB RAM and 8–12 GB dedicated VRAM was **incorrect** and has been replaced everywhere by the verified profile.
- Verified profile: AMD Ryzen 5 5500U (6 physical / 12 logical cores), 7.3 GB usable system RAM, AMD integrated graphics with shared memory, no CUDA, Windows-first, ~115 GB free disk at inspection time.
- See [TECH_STACK.md](docs/TECH_STACK.md) for the full profile and [RESOURCE_MANAGEMENT.md](docs/technical/RESOURCE_MANAGEMENT.md) for the resulting constraints.

## [0.1.0] — Unreleased

Runnable foundation verified in Phase 1. This is not an MVP release; media workflows and release approval remain future work.

[Keep a Changelog]: https://keepachangelog.com/en/1.1.0/
