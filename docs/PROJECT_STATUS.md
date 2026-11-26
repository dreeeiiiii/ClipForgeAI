# Project Status

`Last updated: 2026-11-26` · **Updated by: Phase 1 foundation session**

---

## Current state

| Field | Value |
| --- | --- |
| **Phase** | **Phase 1 — Project Foundation (owner-approved)** |
| **Milestone** | M1: Foundation in progress; P1-01 through P1-14 complete; exit verification in progress |
| **Overall progress** | Phase 0 of 9 complete · 25 of 128 tasks done (19.5%) |
| **Runnable software** | Backend health/config skeleton; frontend shell built; media processing not implemented. |
| **Repository** | Initialized on main; local checkpoint authorized; no remote push |
| **Next phase entry** | Phase 1 approved 2026-11-26; Phase 2 requires approval |

## Next recommended task

> **Phase 1 exit verification only: browser and final contract review.**
> Phase 2 implementation remains unapproved.
> P1-01 verified; no Phase 1 approval blocker.

## Completed work

- 2026-11-26: Owner approved Phase 1 and ADR-010. P1-01 verified: dependency dry run/install, pip check, direct pins/imports, Git ignore assertions, Ruff checks. Configuration remains a template until P1-02.

| When | What |
| --- | --- |
| 2026-11-26 | Workspace inspected: empty directory; only pre-existing file is `.vscode/settings.json` (user theme customization — **preserved untouched**) |
| 2026-11-26 | Hardware probed and recorded (supersedes the incorrect 32 GB / 8–12 GB VRAM assumption) |
| 2026-11-26 | 50 documentation files created: 3 root, 12 project, 14 technical, 4 design, 6 development, 11 ADRs |
| 2026-11-26 | ADR-010 recorded: low-resource sequential processing architecture |
| 2026-11-26 | Task backlog created: 128 tasks across 10 phases + future backlog |
| 2026-11-26 | Documentation consistency and link audit performed |

## Work in progress

Phase 1 foundation. P1-01 through P1-14 complete; exit verification in progress; Phase 1 exit verification. All 14 foundation tasks implemented; 121 backend / 6 frontend tests pass. No Phase 2 implementation. System endpoints and status bar connected; 95 backend / 6 frontend tests pass. Worker skeleton verified (88 tests, Ruff, mypy); pipeline handlers remain future-phase work.

Real P1-08 probe at 2026-11-26T13:22:27Z: total usable physical RAM 7,866,085,376 bytes; available 943,218,688 bytes; DXGI AMD adapter reports 519,634,944 reserved bytes and 3,933,042,688 shared-capacity bytes. Dedicated physical VRAM remains zero for the integrated adapter. `libx264` tiny encode succeeded; hardware encode remains unverified. Ollama 0.40.16 reported the existing models and no resident models. These are observations, not processing benchmarks.

## Verified hardware profile

Recorded from direct inspection (authoritative — see [TECH_STACK](TECH_STACK.md)):

| Item | Value |
| --- | --- |
| CPU | AMD Ryzen 5 5500U — 6 physical / 12 logical |
| RAM | 8 GB installed → **~7.3 GB usable** (observed **~0.7 GB free** during inspection) |
| GPU | AMD Radeon Graphics **integrated** — shared memory, **no CUDA, no dedicated VRAM** |
| Storage | ~115 GB free on C: |
| OS | Windows, 64-bit |
| Python | 3.11.9 ✅ |
| Node/npm | ✅ |
| Git | ✅ |
| FFmpeg | 9.0.1 full build — `libass` ✅ `libx264` ✅ (`nvenc`/`amf` present-but-unverified) |
| Ollama | ✅ installed; models present: `qwen3:8b` (5.2 GB), `qwen3-coder` (18 GB) |
| Qwen3 1.7B | ❌ **not installed** (manual download deferred to Phase 4) |
| yt-dlp | ❌ **not installed** (Phase 2 prerequisite) |

## Known issues

Starlette test client emits an httpx deprecation warning. Tests pass; no replacement dependency added.

| # | Issue | Impact |
| --- | --- | --- |
| K1 | Only ~0.7 GB RAM free while a browser is open | Preflight will frequently refuse to start heavy stages until memory is freed |
| K2 | `qwen3-coder` (18 GB) is installed but cannot fit in RAM | Must never be selectable as a default; recommend cleanup (owner decision only) |
| K3 | No render/transcription/AI benchmarks exist yet | All performance figures in the docs are `ESTIMATE` |
| K4 | FFmpeg hardware encoders unverified on the iGPU | CPU `libx264` is the only assumed encode path |
| K5 | Model and renderer defaults are provisional | Locked only after Phase 4/5 benchmarks |

## Blockers

| # | Blocker | Blocks | Resolution |
| --- | --- | --- | --- |
| B2 | Qwen3 1.7B not downloaded | Phase 4 AI work | Manual `ollama pull` at Phase 4 preflight (never automatic) |
| B3 | yt-dlp not installed | Phase 2 URL import | Install during Phase 2 setup |

No blocker affects documentation.

## Pending decisions

| # | Decision | Status | Where |
| --- | --- | --- | --- |
| D1 | Qwen3 1.7B vs 4B as default | `PROPOSED` → benchmark-gated | [OPEN_QUESTIONS](OPEN_QUESTIONS.md) Q-01 |
| D2 | Whisper `base` vs `small` for Taglish | `PROPOSED` → benchmark-gated | Q-02 |
| D3 | Preferred face detector (MediaPipe vs OpenCV) | `PROPOSED` → benchmark-gated | Q-03 |
| D4 | Encoder defaults (preset/CRF/threads) | `ESTIMATE` → benchmark-gated | Q-04 |
| D5 | Project license | **Unresolved** | Q-08 |
| D6 | AMF hardware encoder viability | **Unresolved** | Q-05 |

## Explicitly not done (do not assume otherwise)

- No models downloaded or media processing. Frontend shell exists; system reporting is connected.
- Database schema/migrations implemented; tests use isolated temporary databases. Daily setup/start/doctor scripts are implemented and verified.
- P1-02: 15 tests, Ruff, mypy and real HTTP health smoke passed.
- Isolated backend dependencies installed and verified; Git initialized.
- No benchmark results of any kind.
- No feature from [MVP_SCOPE](MVP_SCOPE.md) §1 is implemented.

## Change history

| Date | Change |
| --- | --- |
| 2026-11-26 | Initial status record; Phase 0 opened and completed; hardware baseline corrected from 32 GB/VRAM assumption to verified 7.3 GB / iGPU profile |
