# Open Questions

`STATUS: ACTIVE` · `Last updated: 2026-12-01`

Unresolved technical and product questions. Each has an ID, impact, and the phase where it must be resolved. Closed questions move to the bottom with their resolution.

**Rule:** an unresolved question must never be silently decided by an implementer. See [DEVELOPMENT_WORKFLOW](development/DEVELOPMENT_WORKFLOW.md) §8.

---

## Blocking a decision (resolve before the noted phase)

P3-01 live verification is blocked by available memory and unknown Ollama residency. The model is installed. See [project status](PROJECT_STATUS.md) for the observed preflight and recovery conditions.

| ID | Question | Impact | Resolve by | Status |
| --- | --- | --- | --- | --- |
| **Q-01** | Is **Qwen3 1.7B** sufficient for highlight selection on this CPU, or is 4B (or a different family) needed? Does 4B even fit alongside OS + FFmpeg on 7.3 GB? | Core editorial quality | Phase 4 benchmark (B3/B5/B6/B7) | `OPEN` |
| **Q-02** | Does Faster-Whisper **`base`** handle Taglish acceptably, or is **`small`** required? `large-v3` is presumed impractical but unverified. | Transcription quality for Filipino content | Phase 3 benchmark (B4/B8) | `OPEN` |
| **Q-03** | Which face detector is the best default here — MediaPipe or OpenCV — in CPU/RAM terms? | Vision quality vs cost | Phase 6 benchmark | `OPEN` |
| **Q-04** | What encoder `preset`/`CRF`/thread settings give acceptable 720p and 1080p render times? | Export speed, disk use | Phase 5 benchmark (B10/B11) | `OPEN` |
| **Q-05** | Do **AMF/QSV** hardware encoders actually work on this AMD iGPU, or are they compile-time noise? | Possible encode speedup | Phase 1 diagnostics + verification test | `OPEN` |
| **Q-06** | What context window (2048 vs 4096) and chunk size best balance quality vs latency at 1.7B scale? | AI latency and cost | Phase 4 benchmark | `OPEN` |
| **Q-07** | Is 480p preview proxy sufficient for judging caption legibility, or is 720p needed? | Preview speed vs usability | Phase 5 usability check | `OPEN` |

## Product / scope questions

| ID | Question | Impact | Status |
| --- | --- | --- | --- |
| **Q-08** | What license will the project use? | Distribution, derivative works | `OPEN` — owner decision |
| **Q-10** | Should the ~60 s default duration allow per-project overrides in the MVP settings UI, or only global config? | Settings UI scope | `OPEN` — spec says configurable; UI extent undecided |
| **Q-11** | Is manual reordering/ranking of highlights by the user in the MVP, or only AI ordering? | Editor/gallery scope | `OPEN` — not in MVP list; defaulting to no |
| **Q-12** | Should project deletion be soft-only in the MVP (with a separate purge action)? | Data safety | `OPEN` — proposed in [DATABASE](technical/DATABASE.md) as soft delete |

## Operational questions

**P2-05 verified boundary:** source inspection is explicitly queued and records reported metadata, not full-file decoding or automatic ingestion chaining. Unknown average FPS/audio layout is null. Generated MP4/Matroska and source-preservation tests pass using existing tools; no environment blocker or new dependency. Probe limits are policy/input defenses, not measured pipeline throughput or a total RAM budget. Metadata JSON currently lives in SQLite; the read-only artifact registry/retention classifier landed in P2-08 (automatic pruning still P8-05).


**P2-04 integration verified, provider limits remain:** owner approved the pinned yt-dlp package. All supported extractor/media requests use guarded, IP-pinned transport; there is no stock downloader fallback. Controlled responses verify the actual extractor and isolated child. Live YouTube availability is unverified; public direct combined MP4/WebM only, with no live/authenticated/DRM/adaptive/challenge handling. Broader provider compatibility requires separately scoped work and updated security tests; Q-21 remains relevant. Native DNS may outlive a caller timeout but has bounded capacity. No model/component downloads. See [SECURITY](technical/SECURITY.md#p2-04-downloader-integration).

**P2-01 environment blockers resolved (2026-12-01):** Approved execution outside the sandbox accesses the existing Python 3.11.9 venv, Node 22.23.1 and npm 10.9.8, permits a Git metadata write probe, and runs the reviewed gate script. No reinstall or policy/ACL changes. API types regenerated; all established gates passed (152 backend, 6 Vitest and 2 Playwright tests). Earlier runtime/Git/script restrictions were execution-context limitations. See [verification evidence](PROJECT_STATUS.md#p2-01-finalization-2026-12-01).

**Q-12 implementation boundary:** approved P2-01 explicitly calls for soft delete and confirmation-gated purge. The checkpoint implements metadata purge only and preserves every disk file. Physical source deletion/disk reclamation is not authorized or implemented by this task; the broader cleanup UX question remains open.

| ID | Question | Impact | Status |
| --- | --- | --- | --- |
| **Q-13** | Artifact retention TTL defaults — how long should regenerable artifacts live? | Disk use on ~115 GB free | `PROPOSED` — `ARTIFACT_TTL_DAYS=30` (30 days) registered as the configurable default by P2-08; cleanup UX and automatic pruning still undecided (P8-05). No behavior change until pruning exists |
| **Q-14** | Should the app warn about (and offer to clean) the installed 18 GB `qwen3-coder` model? | User confusion, disk | `OPEN` — deletion requires explicit owner permission |
| **Q-15** | Queue bound default (`MAX_QUEUED_JOBS`) and per-project clip limits? | Memory/disk pressure | `OPEN` — proposed value 5 in settings example |
| **Q-16** | How should the app behave when free RAM is consistently below the reserve (e.g. always ~0.7 GB with a browser open)? | Usability | `OPEN` — options: refuse, warn-and-proceed with lower reserve, or guide the user |
| **Q-17** | Is CPU temperature reliably measurable on this laptop? Benchmark B12 depends on it. | Benchmark completeness | `OPEN` |
| **Q-18** | Should model downloads be initiated from the UI (with confirmation) or stay a documented manual step? | Onboarding friction vs safety | `OPEN` — spec currently says manual + never automatic |
| **Q-25** | New Project settings: `POST /projects` accepts only `{name}`, so clip settings (duration/clip count/language/AI profile/export profile) cannot be persisted as project defaults. What bounds and write API should they use? | Settings UX vs pipeline contract | `OPEN` — P2-09 collects and validates them session-only; `PROPOSED` bounds: duration 30–90 s (EDL example), clip count 1–10; persistence needs a settings-write API owned by a later task |

## Technical unknowns (no decision yet, just risk)

| ID | Unknown | Notes |
| --- | --- | --- |
| **Q-19** | Actual peak memory of a full pipeline run | Planning estimate ~2.6 GB exists but **is not measured** — see [RESOURCE_MANAGEMENT §9](technical/RESOURCE_MANAGEMENT.md) |
| **Q-20** | Sustained CPU throughput under thermal limits (15 W APU) | Long renders may throttle; measure in B12 |
| **Q-21** | yt-dlp longevity against platform changes | Isolate importer; local upload remains the primary path |
| **Q-22** | Cross-process SQLite write contention under real UI load | Mitigated by single-writer discipline; verify in P8 |
| **Q-23** | Caption sync tolerance that viewers actually notice | Benchmark B9 + human check |
| **Q-24** | Whether hierarchical chunking degrades highlight quality vs a single-pass (unavailable) prompt | Compare in B7 |

## Closed questions

| ID | Question | Resolution | Date |
| --- | --- | --- | --- |
| Q-A | What hardware does the target machine actually have? | Probed: Ryzen 5 5500U, 7.3 GB usable RAM, AMD iGPU, no CUDA — see [PROJECT_STATUS](PROJECT_STATUS.md) | 2026-11-26 |
| Q-B | Fixed 3.5 GB soft / 6 GB hard memory budget? | **Rejected** — unsafe with only 0.7 GB free; replaced by dynamic gating with a ~1.5 GB system safety reserve ([ADR-010](decisions/010-low-resource-sequential-processing.md)) | 2026-11-26 |
| Q-C | Should Qwen3 8B be the default model? | **No** — non-default; leaves insufficient headroom. Existing installs untouched | 2026-11-26 |
| Q-D | Where does hardware diagnostics live? | Moved from Phase 8 → **Phase 1** | 2026-11-26 |
| Q-E | Run Vite dev server daily? | **No** — FastAPI serves the built frontend; Vite only during UI development | 2026-11-26 |
| Q-09 | Facebook and YouTube metadata in the MVP? | **Approved by owner**: both metadata generation paths included; automatic posting/scheduling excluded | 2026-11-26 |
| Q-F | Default export resolution? | **1080 × 1920** target with 720 × 1280 option; preview default **480p** | 2026-11-26 |

---

**Adding a question:** append to the appropriate table with the next `Q-nn` ID, an impact statement, and a status of `OPEN`. Update this file's date.

## P2-02 verification limits

- Signature checks and P2-05 FFprobe metadata inspection are implemented; whole-file decoding/playability validation remains later work. Upload publication and SQL commit cannot form one atomic cross-resource transaction: a crash in that gap can leave a complete unreferenced source. Such files are preserved, never auto-deleted. Crash reconciliation remains future work; this is not a disk-reclamation feature. No environment blocker remains for the verified P2-02 gates.

## Foundation verification notes

P2-06 verification limits: normalized PCM WAV generation and cache integrity are tested with generated media; ASR quality, long-recording throughput and peak memory have not been benchmarked. The WAV profile refuses RIFF-size overflow, uses a configurable deadline and preserves older damaged/missing artifact records. A crash between derived-file rename and SQL commit can leave an unreferenced generated file; it cannot be reused without a registered hash. The read-only registry/startup verification landed in P2-08; automatic retention/reconciliation pruning remains P8-05. No new environment blocker or dependency approval is required.

- P1-02: Starlette TestClient deprecates httpx in favor of httpx2. Current tests pass. Keep the existing approved test dependency until migration is needed.

- P1-06: npm flags ESLint 9 as unsupported upstream. Existing pinned ESLint/TypeScript ESLint pair passes gates; assess a compatible supported upgrade separately.

- P1-08: shared GPU current usage and page-file capacity are unmeasured (null), distinct from DXGI shared capacity/commit limit. Integrated adapter classification uses the detected model name; unknown adapters remain unclassified. No performance or hardware encode benchmark was run.
