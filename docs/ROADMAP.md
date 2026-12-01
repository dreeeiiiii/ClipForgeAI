# Roadmap

`STATUS: APPROVED` · `Last updated: 2026-12-01`

**Authority for:** phase order, entry/exit criteria, and milestone priorities.
Tasks live in [TASKS.md](TASKS.md); live status in [PROJECT_STATUS.md](PROJECT_STATUS.md).

---

## Guiding sequencing rules

1. **Vertical slice first.** Get one clip end-to-end before polishing any single stage.
2. **Diagnostics early.** Hardware behavior must be known before defaults are locked (moved from Phase 8 → Phase 1).
3. **Benchmarks gate decisions.** Model and encoder defaults stay provisional until measured.
4. **Deterministic before clever.** Simple reliable editing rules ship before advanced effects.
5. **Nothing from the excluded list** ([MVP_SCOPE §2](MVP_SCOPE.md)) without explicit approval.

## Timeline

```mermaid
flowchart LR
    P0["Phase 0<br/>Planning & docs<br/>✅ COMPLETE"] --> P1["Phase 1<br/>Foundation<br/>+ diagnostics"]
    P1 --> P2["Phase 2<br/>Media ingestion"]
    P2 --> P3["Phase 3<br/>Transcription"]
    P3 --> P4["Phase 4<br/>AI highlights<br/>+ benchmarks"]
    P4 --> P5["Phase 5<br/>First end-to-end<br/>vertical video"]
    P5 --> P6["Phase 6<br/>Intelligent editing<br/>(EDL depth)"]
    P6 --> P7["Phase 7<br/>Web editing workspace"]
    P7 --> P8["Phase 8<br/>Reliability &<br/>optimization"]
    P8 --> P9["Phase 9<br/>MVP release"]
    P9 -.-> F["Future phases"]
```

> Order note: the EDL schema is defined **before** the rendering engine (Phase 5), so EDL schema work sits at the end of Phase 4 / start of Phase 5. Phase 6 adds EDL depth (zooms, silence, reframing) on top of that foundation.

---

## Phase 0 — Planning and documentation ✅

**Goal:** establish vision, architecture, specs, standards, and acceptance criteria.
**Status:** COMPLETE (this session — 50 documentation files).
**Exit criteria:** all required docs exist, links resolve, ADRs recorded, task system created. ✅

## Phase 1 — Project foundation

**Goal:** runnable skeleton with health checks and hardware awareness.

**Status:** COMPLETE (2026-11-26); all 14 tasks and exit verification passed. Phase 2 authorized on 2026-12-01.

**Finalization recheck:** acceptance evidence, task totals and process cleanup reconfirmed; the short closed-port diagnostic timeout is resolved as a verification-probe outcome. See [PROJECT_STATUS](PROJECT_STATUS.md) and the acceptance audit in [TASKS](TASKS.md). The owner subsequently authorized Phase 2.

- Initialize repository, `.gitignore`, `.env.example`, pinned deps.
- Backend skeleton: FastAPI app, config, DI composition root, health endpoint.
- Database: Alembic, initial schema (projects/jobs/artifacts), WAL config.
- Worker skeleton: claim loop, state machine, checkpoint plumbing, graceful shutdown.
- Frontend skeleton: Vite + React + TS + Tailwind + shadcn, router, layout shell, API client.
- **Hardware diagnostics (moved here from Phase 8):** CPU, cores, RAM total/available, GPU dedicated vs shared VRAM, disk, FFmpeg capabilities, encoder availability, Ollama connectivity, installed models, recommended profile. No auto-downloads.
- Startup scripts (`setup.ps1`, `start.ps1`, `doctor.ps1`).
- Test harness: pytest/vitest/eslint/ruff/tsc wired; CI-equivalent local command.
- Static frontend serving from FastAPI.

**Exit criteria:** VERIFIED: API/worker startup, real diagnostics in the browser, 128 backend / 6 Vitest / 2 Playwright tests, all quality gates and clean-source setup. `start.ps1` uses the verified supervisor; no Vite process is needed for normal use.

## Phase 2 — Media ingestion

**Status:** COMPLETE (2026-12-01). P2-01 through P2-10 and the full exit gates passed: guarded upload and controlled YouTube acquisition, explicit metadata/audio/proxy stages, artifact registry, ingestion UI and hostile-media coverage. Live YouTube provider availability remains unverified. Phase 3 is authorized but begins only on owner `/resume`; Phase 4 remains gated.

**Goal:** get a source video into the project with metadata.

- Project CRUD (create/list/rename/delete, soft delete).
- Local upload: streamed, size/type limits, path validation.
- Authorized YouTube import (`yt-dlp` installed, URL validation, SSRF protections, authorization notice).
- `ffprobe` metadata extraction.
- Audio extraction + 480p preview proxy generation.
- Source registry + storage layout ([STORAGE](technical/STORAGE.md)).

**Exit criteria:** both import paths produce a project with metadata, normalized audio, and a proxy; hostile URL/path tests pass.

## Phase 3 — Transcription

**Goal:** word-level transcript persisted as a first-class artifact.

- Faster-Whisper adapter: CPU INT8, configurable threads, low-memory settings.
- `base` multilingual default; `small` available as option.
- Word-level timestamps; language selection (`auto`/en/fil) + Taglish evaluation.
- Transcript normalization with `segment_id` / `word_id`.
- Structured persistence + bulk insert.
- Voice activity detection where appropriate.
- **Benchmark B4/B8:** transcription speed and English/Taglish accuracy on short samples.

**Exit criteria:** a 60 s sample yields a validated, queryable, word-timed transcript; benchmarks recorded.

## Phase 4 — AI highlight intelligence

**Goal:** Ollama selects and ranks highlights from a long transcript.

- Ollama adapter behind `AiProvider`; **model download is a manual preflight step** (`ollama pull qwen3:1.7b`).
- Hierarchical chunk analysis (context 2048–4096, small chunks, segment IDs).
- Structured JSON + Pydantic validation; bounded retries; degraded rule-based fallback.
- Highlight candidate generation, editorial scoring, dedup, timestamp validation.
- Prompt responsibilities (7 roles as prompts, not agents).
- Social metadata + hook generation.
- **Benchmarks B3, B5, B6, B7:** model load, inference speed, JSON reliability, selection quality.
- **EDL schema definition and contract tests (freeze before rendering).**

**Exit criteria:** short and long transcripts produce validated highlight sets with scores; model choice validated by data; EDL schema frozen.

## Phase 5 — Core video rendering

**Goal:** **first end-to-end vertical slice (the priority milestone).**

```
local video → transcription → Ollama highlight selection → validated EDL
  → vertical reframing (center-crop acceptable) → animated captions → MP4 export
```

- EDL → FFmpeg filter graph; `libx264` CPU baseline; streaming, thread caps.
- 480p preview render + 1080×1920 export (720×1280 option).
- ASS caption generation + libass burn-in; base presets.
- Silence removal + loudnorm (simple, reliable rules).
- Export validation (resolution, duration, audio, decodability).
- **Benchmarks B10/B11/B1:** peak memory and render durations at 720p/1080p.
- Minimal gallery + preview + download UI.

**Exit criteria:** MVP acceptance criteria 1–12 achievable on this machine; a playable 1080×1920 MP4 with synced captions exists.

## Phase 6 — Intelligent editing

**Goal:** EDL depth: framing, zooms, cuts — still deterministic.

- Effects registry with versioned effects.
- Face detection/tracking + speaker-aware framing with **center-crop fallback** (never blocking).
- Smart zooms (rule-based), jump cuts with min-segment constraints.
- Silence removal refinement (transcript + audio energy).
- EDL versioning UI hooks (rollback, diff summary).
- Memory preflight + model lifecycle verification hardened.
- **Benchmarks:** vision sampling cost, framed-vs-fallback quality.

**Exit criteria:** clips reframe automatically with fallback; toggling effects changes output only as declared; two heavy stages provably never overlap.

## Phase 7 — Web editing workspace

**Goal:** manual editing and customization.

- Generated clips gallery with scores (labeled as estimates) and badges.
- Preview player (480p proxy).
- Editor: trim, caption correction/re-time/style/emphasis, crop correction, effect toggles, metadata editing.
- EDL version history + rollback; re-render flow.
- Settings page: models, threads, thresholds, profiles, storage.
- Export page with profile choice.
- Progress UX: stage timeline, `waiting_memory` explanation, cancel/retry.

**Exit criteria:** a user can fix a caption, adjust crop, and re-export without touching the command line.

## Phase 8 — Reliability and optimization

**Goal:** production-grade robustness on weak hardware.

- Job recovery, cancellation, retries, checkpoint verification end-to-end.
- Cache invalidation correctness (caption edit re-runs 14–16 only).
- Hardware-aware processing settings from diagnostics.
- Low-memory safeguards complete ([RESOURCE_MANAGEMENT §7](technical/RESOURCE_MANAGEMENT.md)).
- Disk retention/cleanup flows.
- Comprehensive tests per [TESTING_STRATEGY](development/TESTING_STRATEGY.md).
- Diagnostics page + resource status bar.
- **Benchmarks B2, B12, B13:** per-stage memory, temperature, cancellation recovery.

**Exit criteria:** kill-and-resume works; all safeguards tested; benchmark set B1–B13 recorded.

## Phase 9 — MVP release

**Goal:** acceptance testing, install docs, release prep.

- Full acceptance run of [MVP_SCOPE §5](MVP_SCOPE.md) (criteria 1–13) on the target machine.
- Installation documentation + startup scripts finalized.
- Troubleshooting guide verified against real failures.
- Documentation consistency pass; remove stale `PROPOSED` tags that are now true.
- Release notes / changelog for `0.1.0`.

**Exit criteria:** all acceptance criteria verified and recorded; owner approval to declare the MVP.

---

## Future phases (out of MVP — require approval)

| Phase | Content | Prerequisites |
| --- | --- | --- |
| F1 | Automatic YouTube/Facebook publishing | OAuth + platform API review + ADR |
| F2 | Scheduling / content calendar | F1 |
| F3 | Social analytics dashboard | F1 + data history |
| F4 | Advanced timeline editing (multi-track, keyframes) | UI investment, scope approval |
| F5 | Performance-driven AI improvements | Hardware upgrade + re-benchmark |
| F6 | Better speaker diarization / VLM reframing | RAM headroom proven |
| F7 | Light-theme + UI polish | Any time |
| F8 | Multi-user / cloud deployment | Explicit architectural reversal (ADR) |

## Risk register (top items)

| Risk | Phase impact | Mitigation |
| --- | --- | --- |
| CPU AI latency too slow for usable UX | P4, P5 | Small chunks, short prompts, caching, honest progress, degraded fallback |
| Measured memory exceeds estimates | P1, P5, P8 | Dynamic gate; revise thresholds from data |
| Whisper `base` Taglish quality insufficient | P3 | Benchmark B8; fall back to `small` |
| yt-dlp breakage / ToS issues | P2 | Isolate importer; keep local-upload path primary |
| FFmpeg encoder performance | P5 | Preview proxies, thread caps, 720p option |
| Scope creep toward a full NLE | P7 | Hard boundary in [MVP_SCOPE](MVP_SCOPE.md), [EDITOR_WORKSPACE](design/EDITOR_WORKSPACE.md) |
