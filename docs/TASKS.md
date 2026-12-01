# Tasks

`STATUS: ACTIVE` · `Last updated: 2026-12-01`

Task backlog by phase. Phases 0, 1 and 2 complete; P2-01 through P2-10 complete (35/128 tasks). Owner authorized Phase 2 on 2026-12-01 and authorized Phase 3 on 2026-12-01; Phase 4 remains gated.

**ID scheme:** `P<phase>-<nn>`. **Priority:** `H` critical path · `M` important · `L` nice-to-have.
**Status:** `pending` · `in_progress` · `blocked` · `done`.

Acceptance criteria (AC) are abbreviated; the owning spec holds the full rule.

---

## Phase 0 — Planning and documentation ✅

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [x] | P0-01 | Inspect workspace, probe hardware, record verified profile | H | — | Hardware values documented in [TECH_STACK](TECH_STACK.md); `.vscode/settings.json` untouched |
| [x] | P0-02 | Create documentation tree + `INDEX.md` + `CHANGELOG.md` | H | P0-01 | 50 files planned; index links every doc |
| [x] | P0-03 | Intent layer: vision, goals, PRD, MVP scope | H | P0-01 | Requirements numbered (FR/NFR), scope boundary explicit, no duplication |
| [x] | P0-04 | Architecture docs: `ARCHITECTURE`, `TECH_STACK`, `REPOSITORY_STRUCTURE` | H | P0-03 | Mermaid diagrams present; module map matches layering |
| [x] | P0-05 | ADRs 000–010 including ADR-010 low-resource sequential processing | H | P0-04 | All 11 ADR files; each has Context/Decision/Consequences/Alternatives/Compliance |
| [x] | P0-06 | Technical specs (14 docs) | H | P0-05 | Stage contracts, EDL schema, memory gate, security threats all specified |
| [x] | P0-07 | Design docs (4 docs) | M | P0-06 | 8 pages inventoried; editor boundary stated |
| [x] | P0-08 | Development docs (6 docs) | M | P0-06 | Windows-first setup; DoD and gates defined |
| [x] | P0-09 | `ROADMAP`, `TASKS`, `PROJECT_STATUS`, `OPEN_QUESTIONS` | H | P0-06 | 9 phases + future; ~125 tasks; status = Phase 0 |
| [x] | P0-10 | `AGENTS.md` + `README.md` | H | P0-09 | ≤120 lines; 20 standing rules; links to detail |
| [x] | P0-11 | Consistency + link + hardware-assumption audit | H | all | Links resolve; no file empty; no stale 32 GB/8B/gpu assumptions; implementation tasks unchecked |

## Phase 1 — Project foundation

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [x] | P1-01 | Initialize git repo, `.gitignore`, `.env.example`, pinned deps | H | P0 | Repo created; `data/`, `.env`, venv, `node_modules` ignored; nothing committed without owner instruction |
| [x] | P1-02 | Backend skeleton: FastAPI app, typed settings, DI composition root | H | P1-01 | `GET /api/v1/health` returns status; invalid config fails fast with a clear message |
| [x] | P1-03 | Database bootstrap: SQLAlchemy + Alembic + WAL + first migration | H | P1-02 | WAL verified at connection; FKs on; `integrity_check` runs at startup |
| [x] | P1-04 | Job table + state-machine helper + atomic claim | H | P1-03 | Illegal transitions rejected; claim test passes under concurrency |
| [x] | P1-05 | Worker entrypoint: claim loop, heartbeat/lease, graceful shutdown | H | P1-04 | Starts/stops cleanly; orphan reconciliation runs before claiming |
| [x] | P1-06 | Frontend skeleton: Vite + React + TS + Tailwind + shadcn + router | M | P1-01 | `npm run lint|typecheck|test` pass; layout shell renders |
| [x] | P1-07 | API client + TanStack Query + Zustand wiring | M | P1-06 | Single network module; typed responses |
| [x] | P1-08 | **Hardware diagnostics module (moved from P8)** | H | P1-02 | Detects CPU, cores, RAM total/available, GPU **dedicated vs shared**, disk, FFmpeg caps, encoders (available/unverified/absent), Ollama connectivity + models; recommends profile; **downloads nothing** |
| [x] | P1-09 | System resource endpoint + Status bar indicator | M | P1-08 | Live available memory/disk/model state visible during work |
| [x] | P1-10 | SSE endpoint + job event plumbing | H | P1-04 | Events persist-then-push; reconnect replays current state |
| [x] | P1-11 | Static frontend serving from FastAPI (SPA fallback) | H | P1-06 | App reachable at `127.0.0.1:8000` with no Vite process |
| [x] | P1-12 | Startup scripts: `setup.ps1`, `start.ps1`, `doctor.ps1` | H | P1-08 | One command boots app; doctor prints hardware report |
| [x] | P1-13 | Quality gates wired: pytest, ruff, mypy, vitest, eslint, tsc | M | P1-02, P1-06 | All gates run and pass from clean checkout |
| [x] | P1-14 | Storage layout + workspace path resolver + tmp cleanup | H | P1-02 | `data/` tree created; traversal/symlink tests pass; sources never touched |

**Finalization acceptance audit (2026-11-26, base checkpoint `7989bad`):** all 14 tasks remain complete. The 82 tracked runtime/test/tooling files exactly match the final clean-source verification archive; backend dependency declarations also match (only install-command comments differ). Existing full-run evidence remains applicable: 128 backend tests, 6 Vitest tests, 2 Playwright tests and all quality gates passed in working/clean source. This closure reran only the 25 relevant worker, SSE and storage tests; all passed. No setup or dependency reinstall was repeated.

| Task | Acceptance criteria confirmed | Existing implementation/test evidence |
| --- | --- | --- |
| P1-01 | Repository, exact dependency pins, environment template and runtime exclusions | Git history; `.gitignore`/`.env.example`; pinned requirements/package lock; closure ignore checks |
| P1-02 | Health response, typed fail-fast settings and application-scoped DI | [Health contracts](../backend/tests/contract/test_health.py), [configuration tests](../backend/tests/unit/test_config.py) |
| P1-03 | Alembic bootstrap, per-connection WAL/FKs and startup integrity | [Database integration](../backend/tests/integration/test_database.py); migrations 001-003 |
| P1-04 | Illegal transitions rejected; globally atomic claim under contention | [Job integration](../backend/tests/integration/test_jobs.py), [state matrix](../backend/tests/unit/test_job_states.py) |
| P1-05 | Claim/heartbeat/lease loop, recovery before claim and clean stop | [Worker integration](../backend/tests/integration/test_worker.py); prior real supervisor smoke; closure rerun passed |
| P1-06 | Approved frontend skeleton, routed layout and frontend gates | [Layout tests](../frontend/src/app/app.test.tsx); saved Vitest/build/gate results; browser render |
| P1-07 | Single network module and generated typed responses; Query/Zustand wiring | [API tests](../frontend/src/lib/api.test.ts), [navigation tests](../frontend/src/stores/navigation.test.ts), generated-type gate |
| P1-08 | CPU/RAM/disk/GPU separation, tool/model inventory and profile; no downloads | [Diagnostic tests](../backend/tests/unit/test_diagnostics.py), [snapshot integration](../backend/tests/integration/test_diagnostics.py); recorded real Windows report |
| P1-09 | Resource endpoint and live memory/disk/model status | [System contracts](../backend/tests/contract/test_system.py), [browser navigation/scroll test](../frontend/e2e/foundation.spec.ts); inspected production screenshots |
| P1-10 | Persist-before-stream events and reconnect state replay | [SSE contract](../backend/tests/contract/test_events.py); prior real HTTP frame; closure rerun passed |
| P1-11 | FastAPI serves built SPA without Vite; API/assets remain isolated | [Static contracts](../backend/tests/contract/test_static.py); production Edge evidence; saved E2E pass |
| P1-12 | Setup/start/doctor entrypoints and real hardware report | [Scripts](../scripts/), [launcher test](../backend/tests/unit/test_launcher.py); previous setup/doctor/supervisor startup and shutdown evidence |
| P1-13 | All gates pass from clean source | [Unified check command](../scripts/check.ps1); saved working/clean Playwright runs both passed; exact source/archive comparison |
| P1-14 | Confined storage layout, traversal/link defenses and source-safe scratch cleanup | [Windows workspace tests](../backend/tests/security/test_workspace.py), worker cleanup tests; closure rerun passed |

**Timeout/interruption resolution:** the final `TimeoutError` was raised by a standalone `socket.create_connection(('127.0.0.1', 18765), timeout=0.5)` cleanup probe after the full gates had passed. It was not a pytest/Playwright/application timeout. A 3-second probe returns `ConnectionRefusedError`; Windows listener/process checks confirm no project API/worker/Playwright process remains. The subsequent final checkpoint `7989bad` was successfully created at 2026-11-26T22:19:42+08:00. There is no interrupted implementation to resume. The separate user/editor setting remains uncommitted.

**Historical implementation checks (progressive counts below are not new closure runs):**

**P1-01 verification (2026-11-26):** dependency resolver dry run, isolated install, `pip check`, exact direct-pin/import checks, and Git ignore assertions passed. Ruff lint/format passed with specifications excluded. No application or frontend exists yet; mypy/pytest/npm gates become applicable in subsequent tasks. Direct Phase 1 backend/test pins only; frontend pins arrive with P1-06 and feature dependencies with their owning phase.

**P1-02 verification (2026-11-26):** 15 pytest tests passed; Ruff lint/format and `mypy backend/app` passed; a real temporary Uvicorn process served health over loopback. Starlette emits an httpx deprecation warning (non-failing). Frontend gates not yet applicable.

**P1-03 verification (2026-11-26):** 17 pytest tests passed; Ruff and mypy passed. Real temporary SQLite files verify migrations, per-connection WAL/FKs, startup integrity, and corrupt-file preservation. Frontend gates not yet applicable.

**P1-04 verification (2026-11-26):** 85 pytest tests passed, including the complete transition matrix, 12 competing claims on real SQLite, queue limits, lease ownership, expired-lease recovery, and migration refusal while leased; Ruff/mypy passed.

**P1-05 verification (2026-11-26):** 88 pytest tests passed; Ruff/mypy passed for app and worker. Windows worker lock, startup orphan recovery, live heartbeat extension, cooperative stop and unsupported-pipeline refusal verified. No media stage handlers registered.

**P1-06 verification (2026-11-26):** frontend lint/typecheck, 2 Vitest layout/router tests and production build passed. Static rendering verifies shell/empty states; full browser integration is checked at phase exit.

**P1-07 verification (2026-11-26):** frontend lint/typecheck, 6 Vitest tests and build passed. API success/error/abort forwarding, UI state toggle and routed shell tested. Pydantic-generated frontend types checked for freshness.

**P1-08 verification (2026-11-26):** 93 backend tests, Ruff/mypy passed. Real Windows CPU/memory/DXGI/disk/FFmpeg/Ollama probe succeeded; snapshot persistence tested. Read-only Ollama endpoints only; native memory failure remains fatal to resource checks. No models changed.

**P1-09 verification (2026-11-26):** 95 backend / 6 frontend tests, Ruff/mypy, frontend lint/types/build passed. Startup snapshot and typed system endpoints tested; resource failures return actionable 503. Status bar polls every 5 seconds while visible. Browser/live verification remains phase-exit work.

**P1-10 verification (2026-11-26):** 96 backend tests, Ruff/mypy passed. Real SQLite SSE tests verify persisted-before-delivery state, monotonic cursor, live delivery, reconnect replay/current snapshot and generator cleanup.

**P1-11 verification (2026-11-26):** 98 backend tests, Ruff/mypy passed. SPA navigation/assets, API/data/hidden-file isolation, method rejection and missing-build guidance tested on Windows. Browser smoke remains phase-exit work.

**P1-12 verification (2026-11-26):** 99 backend tests, Ruff/mypy and PowerShell syntax checks passed. `setup.ps1 -SkipInstall` built/migrated/reported hardware. Real supervisor smoke verified API+worker startup, real diagnostics, SPA navigation and SSE over HTTP, then graceful shutdown and lock release; no Vite/models changed. Default dependency install path is validated again at phase exit.

**P1-13 verification (2026-11-26):** `scripts/check.ps1` passed in the working repository and a clean source snapshot with a fresh venv and npm ci: 100 backend / 6 frontend tests, dependency checks, Ruff format/lint, mypy, generated-type freshness, ESLint/tsc/build. Full default setup completed in the clean snapshot. No models downloaded.

**P1-14 verification (2026-11-26):** 121 backend / 6 frontend tests and every `check.ps1` gate passed. Real Windows junction/hard-link tests, traversal/ADS/device-name inputs, protected sources, TTL cleanup, worker startup/shutdown cleanup and late-expiring orphan recovery verified. Browser/exit review subsequently passed (see exit verification below).

**Final automated E2E verification (2026-11-26):** expanded `scripts/check.ps1` passed in the working repository and clean source with npm ci: 128 backend tests, 6 Vitest tests, 2 Playwright tests using installed Edge, all lint/type/format/contract/build gates. Test server stopped.

**Phase 1 exit VERIFIED (2026-11-26):** final clean-source and working-repository gates passed (128 backend / 6 frontend tests). Real supervisor/HTTP/SSE, Vite origin controls, Edge browser render/visual inspection and clean shutdown passed. Phase 2 subsequently authorized on 2026-12-01.

**Phase 1 exit:** `start.ps1` boots the app, diagnostics show real detected values, all gates pass.

## Phase 2 — Media ingestion

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [x] | P2-01 | Project CRUD + soft delete (**done**) | H | P1-03 | Create/list/rename/delete works; purge requires confirmation |
| [x] | P2-02 | Upload endpoint: streamed, size/type limits (**done**) | H | P1-14 | No whole-file buffering; `413` on oversize; magic-byte check |
| [x] | P2-03 | URL validation + SSRF protections (host allow-list, redirect re-check, rebinding defense) (**done**) | H | P1-14 | Loopback/RFC1918/link-local/redirect tests pass |
| [x] | P2-04 | yt-dlp adapter + authorization notice (**done**) | H | P2-03 | Authorized URL imports; malformed/forbidden URLs rejected with clear reasons |
| [x] | P2-05 | `ffprobe` metadata extraction (**done**) | H | P2-02 | Duration, resolution, codec, fps, audio layout persisted |
| [x] | P2-06 | Audio extraction (normalized, ASR-ready) (**done**) | H | P2-05 | Artifact written + hashed; cache key prevents re-extraction |
| [x] | P2-07 | 480p preview proxy generation (**done**) | M | P2-05 | Proxy plays; used for editor scrubbing |
| [x] | P2-08 | Source artifact registry + retention classes (**done**) | M | P1-14 | Sources protected; derived marked regenerable |
| [x] | P2-09 | Ingestion UI: New Project page (URL/upload + settings) (**done**) | H | P2-01 | Both paths reachable; validation errors shown inline |
| [x] | P2-10 | Hostile media tests (traversal, oversized, malformed) (**done**) | H | P2-02 | All rejected safely; no partial files left |

**Phase 2 exit:** both import paths yield a project with metadata, audio, proxy; security tests pass.

**P2-01 complete (2026-12-01):** Existing Python/Node tools, Git metadata writes and gate script verified through approved execution outside the sandbox. Regenerated API types; full scripts/check.ps1 passed: dependency check, Ruff lint/format, mypy, 152 pytest tests, contract freshness, ESLint, tsc, 6 Vitest tests, production build and 2 Playwright tests. CRUD/soft delete, confirmation-gated metadata purge, active-job/lease guards, enqueue/delete serialization, FK integrity and source preservation verified. No disk deletion, dependency change or P2-02 work. Stop for owner /resume.

**P2-02 complete (2026-12-01):** Raw-body upload streams through bounded writes to exclusive scratch files, with incremental SHA-256, configurable byte cap/disk floor, extension/MIME/container-signature checks, generated publication names and durable upload receipts. Migration 004 preserves existing projects. Failure/disconnect/cancellation cleanup, deletion during upload, no-overwrite publication, source junction rejection and metadata-only purge verified. Full scripts/check.ps1 passed: 190 backend, 6 Vitest and 2 Playwright tests, lint/format/types/contracts/build/dependency check. A real loopback chunked HTTP smoke uploaded a generated 64x64 MP4, verified stored SHA-256 and independent ffprobe, rejected chunked oversize with 413, confirmed scratch cleanup and source preservation through purge. No dependency/model changes; no processing jobs or upload UI. Stop for owner `/resume` before P2-03.

**P2-03 complete (2026-12-01):** Implemented exact YouTube host/port validation, public-only DNS answer policy, direct numeric-address connection pinning with original TLS SNI/hostname and HTTP Host, per-hop redirect revalidation, bounded response streaming, byte caps and shared deadlines. No proxy/cookie/automatic-redirect path. 123 focused cases include hostile URLs/IPs, mixed DNS answers, same-host DNS rebinding, real local HTTP/TLS, certificate/hostname rejection, internal redirects and trickle timeout. Full scripts/check.ps1 passed: 313 backend, 6 Vitest and 2 Playwright tests, dependency check/lint/format/types/contracts/build. No external-network tests, new dependency, model/media changes or migration. Reusable internal boundary only; every yt-dlp/extractor/media request still needs protected integration in P2-04. Stop for owner `/resume` before P2-04.

**P2-04 complete (2026-12-01):** Owner approved the pinned yt-dlp 2026.11.23 dependency; installed it in the existing venv with no optional components. Acknowledged JSON source requests persist durable worker jobs; the worker launches a fixed isolated Python child with typed stdin. All supported extractor/media requests use the guarded transport, including HTTPS Google Video subdomains; no stock downloader/network fallback. Public direct combined MP4/WebM acquisition, job status/cancel, lease checks, hash-checked recovery, source preservation, migration 005 and the displayed/generated authorization notice are verified. Full scripts/check.ps1 passed: 355 backend, 6 Vitest and 2 Playwright tests, plus dependency/lint/format/type/contract/build gates. Real child tests use controlled YouTube responses and the real pinned extractor; live YouTube availability was not tested. Live/authenticated/DRM/adaptive-only/challenge-dependent sources remain unsupported and fail clearly. Windows child environment corrected and reverified; no stray cache directory. No models, remote push or P2-05 work. Stop for owner `/resume`.

**P2-05 complete (2026-12-01):** Added explicit queued source inspection and source-detail APIs, an isolated/bounded/cancellable FFprobe adapter, and migration 006 for persisted duration, dimensions, video codec, average FPS and versioned audio layout/codec/sample-rate/channel metadata with hash/probe provenance. Uses existing FFprobe/FFmpeg; no new dependency. Real generated MP4 (audio/silent) and Matroska tests verify metadata and source preservation. API → queue → worker → FFprobe → persistence/restart, cancellation/reaping, output/time limits, path/junction rejection, duplicate admission, lease/hash guards, migration/FK integrity and metadata-only purge are verified. Full scripts/check.ps1 passed: 399 backend, 6 Vitest and 2 Playwright tests plus dependency/lint/format/type/contract/build gates. Unknown FPS/layout stays null; metadata inspection is not full-file decoding. Acquisition remains separate; no audio/proxy stage or P2-06 work. Stop for owner `/resume`.

**P2-06 complete (2026-12-01):** Added explicit audio job submission and artifact metadata APIs, the sequential worker handler and bounded/cancellable FFmpeg extraction. The versioned profile produces normalized mono 16 kHz signed 16-bit PCM WAV. Artifacts are validated, SHA-256 hashed and registered with source/profile/stream cache keys; valid cache hits skip FFmpeg and missing/damaged/obsolete entries regenerate to unique derived paths. Migration 007 preserves existing artifacts and adds indexed input keys/metadata. Publication/checkpointing rechecks source, project, cancellation and live ownership atomically. Real generated audio, silence, loudness measurement, cache/restart, queue races, rejected-publication cleanup, child reaping, path/junction safeguards, migration preservation and metadata-only purge pass. Full scripts/check.ps1 passed: **433 backend, 6 Vitest and 2 Playwright tests**, plus dependency/lint/format/type/contract/build gates. Source media, purge safeguards and existing models are preserved. No dependencies, downloads, remote push, proxy work or P2-07 implementation. Stop for owner `/resume`.

**P2-07 complete (2026-12-01):** Added explicit preview-proxy job submission and artifact metadata APIs, the sequential worker handler and bounded/cancellable FFmpeg encode with FFprobe output validation. The versioned profile encodes even-dimension 480p-class MP4 (short side 480, long side capped by `PREVIEW_HEIGHT`, no upscaling, rotation-aware display dimensions) with CPU `libx264` ultrafast/CRF 28, `yuv420p`, `+faststart` and optional AAC audio. Artifacts are validated (video stream, exact dimensions, duration tolerance), SHA-256 hashed and registered with `kind='preview'` under source/profile cache keys; valid cache hits skip FFmpeg and damaged/obsolete entries regenerate to unique derived paths. No migration was needed; migration 007's `cache_key`/`metadata_json` columns are reused. Job status/cancel endpoints extended to `generate_proxy`. Real generated MP4 (landscape/portrait/small), playability decode, dimension/no-upscale, cache/restart/purge, queue races, rejected-publication cleanup, child reaping, path/junction safeguards and metadata-only purge pass. Full scripts/check.ps1 passed: **479 backend, 6 Vitest and 2 Playwright tests**, plus dependency/lint/format/type/contract/build gates. Source media and purge safeguards are preserved. No dependencies, downloads or remote push. Editor scrubbing consumption remains later work. Continuous owner authorization covers P2-08 next.

**P2-08 complete (2026-12-01):** Added a pure path-based retention classifier (`RetentionClass`, `retention_class()`), a read-only `GET /api/v1/projects/{id}/artifacts` registry (sources always `protected`, artifacts classified at read time, per-class totals, effective `ARTIFACT_TTL_DAYS`), a startup `verify_registered_artifacts` check that logs missing/invalid/junctioned artifacts without deleting anything, and `ARTIFACT_TTL_DAYS=30` as a configurable default (Q-13 recorded as PROPOSED, not closed). Classification mirrors `Workspace` rules: any `sources` component is protected, `tmp/` scratch, `logs/` logs, `derived/`+`artifacts/` regenerable, `clips/` user output; hostile/unknown paths return `None` and are never deletable. No migration (path-derived classes cannot drift), no pruning (P8-05), no deletion of any kind. Full scripts/check.ps1 passed: **548 backend, 6 Vitest and 2 Playwright tests**, plus dependency/lint/format/type/contract/build gates. Unit/contract/integration/security tests cover classification matrices, hostile paths, junction refusal, registry persistence across restart, TTL reporting, purge-row-vs-file behavior and startup verification. Source media and metadata-only purge safeguards preserved. No dependencies, downloads or remote push. Ingestion UI (P2-09) is next.

**P2-09 complete (2026-12-01):** Added the New Project page at `/projects/new` (sidebar entry + dashboard CTA) with both source paths: raw YouTube URL submission (server-served/generated authorization notice beside the controls, mandatory `authorized` acknowledgement, canonical notice version) and local file upload (extension allow-list, explicit MIME derived from the extension, raw-body POST via the API client). Client-side validators cover name (1–200, no control characters), HTTPS YouTube URL, file type/emptiness and clip settings (duration 30–90 s default 60, clip count 1–10 default 4, language auto/en/fil, AI profile, export profile); server 422 `detail` locations and transport error codes map to inline field errors, unmapped errors render as a code/message/hint alert. The API client now carries `code`/`hint`/`retryable`/`detail`/`trace_id` on `ApiError` and exposes create-project, notice, import, upload, job status/cancel calls. If project creation succeeds but source submission fails, retry resubmits only the source. Settings are collected and validated but **not persisted** (no settings-write API exists); recorded as Q-25, with session-only display on the success panel. Full scripts/check.ps1 passed: **548 backend, 41 Vitest and 5 Playwright tests**, plus dependency/lint/format/type/contract/build gates. Playwright verifies both paths end-to-end against the live API (real 16-byte ftyp MP4 upload → 201; acknowledged YouTube URL → 202 queued job) and inline validation on empty submit. No backend change, migration, dependency or model download. Hostile media tests (P2-10) are next.

**P2-10 and Phase 2 exit complete (2026-12-01):** Added hostile-media integration coverage proving traversal and Windows drive-style upload names can only become generated source paths, ADS names are rejected without partials, and signature-valid malformed MP4 input fails FFprobe and cannot enqueue audio/proxy artifacts. Existing tests cover MIME/signature mismatches, empty/truncated inputs, declared and chunked oversize bodies, forged lengths, disk-floor refusal, source/derived path confinement, junction/hard-link refusal, SSRF/rebinding, fixed list-form FFmpeg commands, cancellation cleanup, foreign Host/Origin rejection and the visible import authorization notice. Application/worker scan found no `shell=True` or `os.system`. The full security suite passed **189 tests**. Full `scripts/check.ps1` passed: **553 backend tests, 41 Vitest tests and 5 Playwright tests**, plus dependency/lint/format/type/generated-contract/build gates. Phase 2 exit is verified from the guarded upload and controlled YouTube acquisition tests plus source-kind-independent inspection/audio/proxy flows. Processing remains explicit queued steps; live YouTube availability, long-media performance and automatic orchestration remain unverified. No dependency, migration, model download, source mutation, remote push or Phase 3 implementation.

## Phase 3 — Transcription

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| blocked | P3-01 | Faster-Whisper adapter: CPU INT8, thread config, low-memory options | H | P2-06 | Spawn and thread cap tested. Local model inference awaits host resource preflight. |
| [ ] | P3-02 | Model selection: `base` default, `small` optional, no auto-download | H | P3-01 | Missing model → clear error with instructions |
| [ ] | P3-03 | Word-level timestamps extraction | H | P3-01 | Words ordered, monotonic, within segments |
| [ ] | P3-04 | Language selection + `auto` detection | H | P3-01 | en/fil/auto stored on transcript |
| [ ] | P3-05 | Transcript normalization with `segment_id`/`word_id` | H | P3-03 | IDs unique; timestamps valid; bulk insert transactional |
| [ ] | P3-06 | Transcript persistence + query API endpoints | H | P3-05 | Readable via API; artifact hashed |
| [ ] | P3-07 | Voice activity detection where appropriate | L | P3-01 | Optional; degrades silently if unavailable |
| [ ] | P3-08 | Taglish evaluation harness | M | P3-05 | Sample-based en/fil/mixed assessment documented |
| [ ] | P3-09 | **Benchmark B4 + B8** (speed, English/Taglish accuracy) | H | P3-01 | Short samples measured; results recorded with hardware+date |
| [ ] | P3-10 | Model unload + verification after transcription | H | P3-01 | Whisper verified not resident before AI block |

**Phase 3 exit:** a 60 s sample yields a validated word-timed transcript; benchmarks recorded.

## Phase 4 — AI highlight intelligence

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [ ] | P4-01 | `AiProvider` port + Ollama adapter (structured JSON, timeouts) | H | P1-05 | Only localhost calls; health + capabilities exposed |
| [ ] | P4-02 | Model preflight + **manual** download instructions (Qwen3 1.7B) | H | P4-01 | Never auto-downloads; existing models never deleted |
| [ ] | P4-03 | Model lifecycle: load → use → unload → **verify** | H | P4-01 | Verification recorded; halt if unload cannot be confirmed |
| [ ] | P4-04 | Transcript chunking (hierarchical, segment-ID based, context-bounded) | H | P3-05 | Full transcript never sent in one prompt (test asserts) |
| [ ] | P4-05 | Pydantic schemas for all AI outputs | H | P4-01 | Every response validated before use |
| [ ] | P4-06 | Bounded retry + rule-based degraded fallback | H | P4-05 | ≤2 retries; pipeline still yields ≥1 usable clip |
| [ ] | P4-07 | Content Analyst + Highlight Selector prompts | H | P4-04 | Candidates reference real segment IDs |
| [ ] | P4-08 | Editorial scoring + rejection rules + dedup | H | P4-07 | Weights per PRD §6; scores labeled as estimates |
| [ ] | P4-09 | Timestamp validation (IDs → times, no invented timestamps) | H | P4-07 | Hallucinated IDs rejected |
| [ ] | P4-10 | Creative Director / Caption Director / Copywriter / QA prompts | M | P4-07 | Hook, titles, descriptions, hashtags, caption plan produced |
| [ ] | P4-11 | Social metadata persistence + provenance | M | P4-10 | Model, prompt version, timestamps recorded |
| [ ] | P4-12 | **EDL schema definition + contract tests (freeze)** | H | P4-05 | All V1–V16 rules have fixtures; TS types generated from schema |
| [ ] | P4-13 | Prompt-injection defense tests | H | P4-05 | Hostile transcript cannot alter output schema |
| [ ] | P4-14 | **Benchmarks B3, B5, B6, B7** | H | P4-01 | Load time, tok/s, JSON reliability, quality ratings recorded |

**Phase 4 exit:** validated highlight sets from short and long transcripts; model choice data-backed; EDL schema frozen.

## Phase 5 — Core video rendering (vertical slice)

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [ ] | P5-01 | EDL → FFmpeg filter-graph compiler (list argv, templates only) | H | P4-12 | No model text reaches argv; deterministic |
| [ ] | P5-02 | Reframe: center-crop → 9:16 (baseline path) | H | P5-01 | Always produces valid 9:16 output |
| [ ] | P5-03 | Segment trim/concat + jump cuts (simple rules) | H | P5-01 | No mid-word cuts (test against word timings) |
| [ ] | P5-04 | Silence removal (simple, reliable) + loudnorm | H | P5-01 | Cuts recorded in EDL; audio normalized |
| [ ] | P5-05 | ASS caption generation from word timings | H | P4-12, P3-05 | C1–C8 validation passes; Filipino glyphs render |
| [ ] | P5-06 | Caption burn-in via libass + base style presets | H | P5-05 | Captions visible and synchronized |
| [ ] | P5-07 | Hook overlay rendering | M | P5-01 | Text length-bounded and escaped |
| [ ] | P5-08 | Preview render (480p) with progress + cancellation | H | P5-01 | `-progress` parsed; cancel leaves no "complete" partial |
| [ ] | P5-09 | Final export 1080×1920 + 720×1280 option | H | P5-08 | Output parses at requested resolution |
| [ ] | P5-10 | Export validation (resolution, duration, audio, decodability) | H | P5-09 | Wrong output rejected; specific reason returned |
| [ ] | P5-11 | Clips gallery + preview player + download UI | H | P5-08 | Preview plays; score labeled as estimate |
| [ ] | P5-12 | **Benchmarks B1, B10, B11** (peak memory, 720p/1080p render time) | H | P5-09 | Recorded; thresholds updated from data |
| [ ] | P5-13 | Vertical-slice E2E test with tiny fixture | H | P5-10 | Full path green without GPU |

**Phase 5 exit:** MVP acceptance criteria 1–12 achievable; a playable 1080×1920 MP4 with synced captions exists.

## Phase 6 — Intelligent editing

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [ ] | P6-01 | Effects registry (versioned, declared in EDL) | H | P5-01 | Every effect has template + validation hook + test |
| [ ] | P6-02 | Frame sampling within highlight ranges (budgeted) | H | P5-01 | Never decodes whole video; budget respected |
| [ ] | P6-03 | Face detector adapter (OpenCV fallback / MediaPipe preferred) | M | P6-02 | Detector failure degrades to center-crop without error |
| [ ] | P6-04 | Track smoothing + crop keyframes | M | P6-03 | No jitter; `vision.json` reports mode+confidence |
| [ ] | P6-05 | Speaker-aware framing heuristic (non-blocking) | L | P6-03 | Never blocks MVP; degrades gracefully |
| [ ] | P6-06 | Smart zoom (rule-based triggers, bounded scale) | M | P6-01 | Zoom stays within crop; restraint rules enforced |
| [ ] | P6-07 | Refined silence removal (audio energy + transcript) | M | P5-04 | No mid-word cuts; buffer respected |
| [ ] | P6-08 | EDL versioning + rollback + diff summary | H | P4-12 | Version history intact; rollback re-renders |
| [ ] | P6-09 | Heavy-slot + memory preflight enforcement in all heavy stages | H | P1-05 | Refusal → `waiting_memory` with message; test asserts single heavy stage |
| [ ] | P6-10 | Model-residency assertion between stages | H | P4-03 | Whisper/Ollama never co-resident (test) |
| [ ] | P6-11 | Vision benchmarks (sampling cost, framed vs fallback quality) | L | P6-04 | Recorded with hardware+date |
| [ ] | P6-12 | Fallback/degraded badges surfaced in UI | M | P6-03 | `fallback_used` / `ai_degraded` visible to user |

**Phase 6 exit:** automatic reframe with fallback; effect toggles behave as declared; concurrency invariants tested.

## Phase 7 — Web editing workspace

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [ ] | P7-01 | Clips gallery: filtering, scores, badges, actions | H | P5-11 | Estimates labeled; degraded states visible |
| [ ] | P7-02 | Editor shell: player, panels, status bar | H | P5-11 | 480p proxy scrubbing; keyboard operable |
| [ ] | P7-03 | Caption panel: text, timing, style, emphasis | H | P5-05 | Edits create EDL version; validation inline |
| [ ] | P7-04 | Crop panel: drag + numeric + mode select + auto/manual override | H | P5-02 | Manual sets `user_adjusted`; auto reset available |
| [ ] | P7-05 | Effects panel: toggles + bounded params | M | P6-01 | Disabled effects hide controls |
| [ ] | P7-06 | Metadata panel: hook/title/descriptions/hashtags + copy | M | P4-11 | Provenance shown; length limits enforced |
| [ ] | P7-07 | Version history + rollback UI | M | P6-08 | Diff summary accurate; rollback confirmed |
| [ ] | P7-08 | Re-render flow with dirty/re-render indicators | H | P7-03 | Stale preview clearly marked |
| [ ] | P7-09 | Processing page: stage timeline, steps, cancel, retry | H | P1-10 | Refresh-safe; retry resumes from checkpoint |
| [ ] | P7-10 | `waiting_memory` UX (available/required/hint) | H | P6-09 | Human-readable explanation + Retry |
| [ ] | P7-11 | Settings page: models, threads, thresholds, profiles, storage | M | P1-08 | Changes apply to new jobs with clear notice |
| [ ] | P7-12 | Export page: profile choice + job + download | H | P5-09 | 1080/720 selectable; validation reported |
| [ ] | P7-13 | Diagnostics page rendering the hardware report | M | P1-08 | Dedicated vs shared VRAM distinguished; warnings shown |
| [ ] | P7-14 | Empty/loading/error states for all pages | M | P1-06 | Defined per [UI_UX §8](design/UI_UX.md) |

**Phase 7 exit:** user fixes a caption, adjusts crop, and re-exports without the command line.

## Phase 8 — Reliability and optimization

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [ ] | P8-01 | Kill-and-resume recovery E2E | H | P1-05 | Worker killed mid-pipeline resumes at last checkpoint |
| [ ] | P8-02 | Cancellation correctness (all stages) | H | P1-05 | No partial presented as complete; temp files cleaned |
| [ ] | P8-03 | Retry policies per error class | H | P1-04 | Backoff, bounded retries, degradation paths verified |
| [ ] | P8-04 | Cache invalidation correctness (caption edit → stages 14–16 only) | H | P4-12 | Test asserts stages 1–13 skipped |
| [ ] | P8-05 | Disk retention/cleanup flows + disk-floor preflight | M | P2-08 | Sources never auto-deleted; cleanup allow-listed |
| [ ] | P8-06 | Full low-memory safeguard suite (12 safeguards) | H | P6-09 | Each safeguard in [RESOURCE_MANAGEMENT §7](technical/RESOURCE_MANAGEMENT.md) tested |
| [ ] | P8-07 | Hardware-aware settings derived from diagnostics | M | P1-08 | Recommendations come from detected values only |
| [ ] | P8-08 | OOM handling: retry with lower threads → guided failure | H | P6-09 | No silent continuation after OOM |
| [ ] | P8-09 | Job event history + structured logs + rotation | M | P1-04 | Any failure reconstructable from logs + `job_events` |
| [ ] | P8-10 | Security test suite (SSRF, traversal, injection, origin/host) | H | P2-03 | All listed cases green |
| [ ] | P8-11 | Frontend E2E suite (full user flows) | M | P7-01 | Critical paths green with mocked slow stages |
| [ ] | P8-12 | **Benchmarks B2, B12, B13** (per-stage memory, temperature, recovery) | M | P5-12 | Recorded; thresholds updated |
| [ ] | P8-13 | Performance/memory regression checks as non-blocking CI markers | M | P8-06 | Opt-in tier; never blocks default run |
| [ ] | P8-14 | Diagnostics + resource bar coverage for all live states | M | P1-09 | Memory/disk/model state always visible |

**Phase 8 exit:** kill-and-resume works, safeguards tested, benchmark set B1–B13 recorded.

## Phase 9 — MVP release

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [ ] | P9-01 | Full acceptance run of [MVP_SCOPE §5](MVP_SCOPE.md) (criteria 1–13) | H | P8-01 | Each criterion verified on the target machine with evidence |
| [ ] | P9-02 | Installation documentation + scripts finalized | H | P1-12 | Fresh-machine install walkthrough succeeds |
| [ ] | P9-03 | Troubleshooting guide verified against real failures | M | P8-10 | Every entry reproduces/fixes as documented |
| [ ] | P9-04 | Documentation consistency sweep | H | all | Statuses accurate; no unimplemented feature claimed working |
| [ ] | P9-05 | Benchmark report assembled; defaults locked from data | H | P8-12 | Provisional values replaced with measured ones (or explicitly kept provisional) |
| [ ] | P9-06 | Copyright/authorization notice present in import flow | M | P2-04 | Notice displayed and acknowledged |
| [ ] | P9-07 | Release notes + changelog for `0.1.0` | L | P9-01 | Changelog accurate |
| [ ] | P9-08 | Final owner acceptance sign-off | H | P9-01 | Explicit approval recorded in [PROJECT_STATUS](PROJECT_STATUS.md) |

**Phase 9 exit:** MVP declared complete with owner approval.

## Future backlog (not scheduled — require approval)

| Done | ID | Task | Pri | Deps | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| [ ] | F-01 | Automatic YouTube publishing | L | P9 | ADR + OAuth + platform compliance |
| [ ] | F-02 | Automatic Facebook publishing | L | P9 | ADR + OAuth + platform compliance |
| [ ] | F-03 | Scheduling / content calendar | L | F-01 | Full scheduling flow |
| [ ] | F-04 | Analytics dashboard | L | F-01 | Data pipeline + UI |
| [ ] | F-05 | Advanced timeline editing | L | P9 | Scope approval + UI design |
| [ ] | F-06 | Speaker diarization / VLM reframing | L | P8 | Proven RAM headroom |
| [ ] | F-07 | Light theme + UI polish | L | P7 | Token-level theme support |
| [ ] | F-08 | Cloud / multi-user deployment | L | P9 | Explicit architectural reversal ADR |

---

## Summary

| Phase | Tasks | Done |
| --- | --- | --- |
| P0 Documentation | 11 | **11** |
| P1 Foundation | 14 | **14** |
| P2 Ingestion | 10 | **10** |
| P3 Transcription | 10 | 0 |
| P4 AI intelligence | 14 | 0 |
| P5 Rendering | 13 | 0 |
| P6 Intelligent editing | 12 | 0 |
| P7 Workspace | 14 | 0 |
| P8 Reliability | 14 | 0 |
| P9 Release | 8 | 0 |
| Future | 8 | 0 |
| **Total** | **128** | **35** |
