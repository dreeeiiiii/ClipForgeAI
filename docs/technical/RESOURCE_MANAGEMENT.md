# Resource Management

`STATUS: PROPOSED (thresholds are estimates until benchmarked) · APPROVED (mechanisms)`

**Authority for:** hardware profiles, diagnostics, dynamic memory gating, model lifecycle, thread limits, and all low-memory safeguards.
Related: [ADR-010](../decisions/010-low-resource-sequential-processing.md) · [ADR-009](../decisions/009-single-worker-concurrency.md) · [ADR-005](../decisions/005-ollama-provider.md)

---

## 1. Purpose

Make the pipeline survivable on a machine with **~7.3 GB usable RAM, an AMD Ryzen 5 5500U, and no discrete GPU**, without relying on Windows virtual memory, and without pretending that a static number is a safety guarantee.

## 2. Verified hardware context

| Item | Value |
| --- | --- |
| CPU | AMD Ryzen 5 5500U — 6 physical / 12 logical, 15 W |
| Usable RAM | ~7.3 GB |
| Available RAM at inspection | **~0.7 GB** |
| GPU | AMD integrated Radeon, **shared system memory**, no CUDA, no dedicated VRAM |
| Free disk | ~115 GB at inspection |
| FFmpeg | 9.0.1 full build — `libass`, `libx264` verified |

**Two facts drive every rule below:** available RAM can drop below 1 GB while other applications run, and there is no GPU to absorb overflow.

## 3. Hardware diagnostics (Phase 1)

`STATUS: APPROVED — moved from Phase 8 to Phase 1`

Diagnostics run on demand and at startup preflight, and persist a `system_snapshot` row.

P1-08 implements Windows diagnostics and snapshot persistence. DXGI reports shared capacity and adapter-reported dedicated allocation separately; recognized integrated adapter names are explicitly labeled as model-name classification, with zero separate physical VRAM. Unknown adapter types have null physical VRAM. Capacity is not current usage; shared usage and page-file size remain null when not measured. Native memory uses GlobalMemoryStatusEx. CPU uses bounded CIM; optional tool failures become warnings. Ollama uses only bounded GET version/tags/ps calls, with redirects/proxies disabled. FFmpeg hardware lists are compile-time presence only; a tiny CPU encode verifies libx264. Profile recommendations based on detected RAM are provisional; they never apply settings or loosen single-stage concurrency.

### Detected capabilities

| Category | Fields |
| --- | --- |
| CPU | exact model string, physical cores, logical threads, architecture |
| Memory | total RAM, available RAM, committed/virtual totals, page file size |
| GPU | device name per adapter; **dedicated VRAM**; **shared GPU memory**; dedicated/adapter status |
| Storage | free and total bytes for each configured path |
| FFmpeg | path, version, build configuration, presence of `libass` / `libx264` / `libx265`, hwaccel list |
| Encoders | `nvenc`, `amf`, `qsv`, `libx264` availability, each marked **available / present-but-unverified / absent** |
| Ollama | service reachable, version, list of installed models with sizes, currently resident models |
| System | OS version, power source if measurable |

**Rule: dedicated VRAM and shared system memory must be reported as distinct values.** An integrated GPU reporting 512 MB "adapter RAM" while borrowing system RAM must be described as *shared memory*, not as available VRAM.

**Rule: recommendations derive from detected values, never from assumed values.**

**Rule: diagnostics never download models.** It reports which models exist and what would be needed.

### Output

```json
{
  "captured_at": "2026-11-26T00:00:00Z",
  "cpu": {"model": "AMD Ryzen 5 5500U with Radeon Graphics", "physical_cores": 6, "logical_threads": 12},
  "memory": {"total_bytes": 7842154496, "available_bytes": 751619276, "shared_gpu_bytes": 0},
  "gpu": [{"name": "AMD Radeon Graphics", "dedicated_vram_bytes": 0, "shared_memory_bytes": true}],
  "storage": [{"path": "C:\\", "free_bytes": 123456789012, "total_bytes": 510000000000}],
  "ffmpeg": {"path": "...", "version": "9.0.1", "libass": true, "libx264": true, "hwaccels": ["amf","qsv","d3d11va"]},
  "encoders": {"libx264": "available", "amf": "present_unverified", "nvenc": "absent"},
  "ollama": {"reachable": true, "models": [{"name": "qwen3:8b", "size_bytes": 5583457485, "default": false}]},
  "recommended_profile": "low-resource",
  "warnings": ["qwen3-coder (18 GB) exceeds physical RAM; not selectable as a default"]
}
```

## 4. Processing profiles

`STATUS: APPROVED as the profile set · PROPOSED as to which model wins each slot`

All three are configurable. **Low-resource is the default and the primary MVP target.**

| Setting | **Low-resource** (this machine) | Balanced (future 16 GB) | Performance (future hardware) |
| --- | --- | --- | --- |
| Compute | CPU-first | CPU-first, GPU-optional | GPU where verified |
| LLM | Qwen3 1.7B quantized | Qwen3 4B or benchmarked alternative | Larger models |
| Whisper | base multilingual **INT8** | small multilingual | medium/large (if measured feasible) |
| Heavy stages concurrently | **1** | 1 (re-evaluated) | configurable |
| Concurrent AI requests | **1** | 1–2 | higher if safe |
| Transcript chunk size | small | medium | larger |
| Context window | 2048–4096 | 4096–8192 | larger where appropriate |
| Preview proxy | **480p (480×854)** | 480p | 720p |
| Export | 720×1280 or **1080×1920** | 1080×1920 | 1080×1920 |
| CPU threads (encode) | capped (≤ 4 default) | capped higher | uncapped |
| Visual analysis | lightweight, sampled frames | higher-quality analysis | advanced speaker detection |
| Encoder | `libx264` CPU | `libx264`, hw if verified | verified hw preferred |

Every value has a configuration key with a documented default; no value is hard-coded in logic.

## 5. Dynamic memory gate (replaces fixed budgets)

`STATUS: APPROVED (mechanism) · ESTIMATE (numbers)`

### 5.1 Why fixed budgets were rejected

A static allowance (e.g. "6 GB for the worker") cannot see concurrent consumers — the browser, Windows itself, Ollama, and FFmpeg all hold memory simultaneously. Inspection showed only ~0.7 GB free. **No fixed budget is treated as a guaranteed-safe envelope.**

### 5.2 Pre-stage algorithm

Executed before **every** heavy stage:

```
1. measured_available   = OS available physical memory
2. measured_committed   = system committed total vs limit
3. process_footprints   = RSS(API) + RSS(worker) + RSS(ollama) + RSS(ffmpeg children)
4. shared_gpu           = shared GPU memory currently attributed
5. stage_requirement    = estimate_for(stage, profile, input_size)
6. required             = stage_requirement
                        + system_safety_reserve          (default ≈ 1.5 GB, ESTIMATE)
                        + transient_overhead              (process spawn, buffers)
7. headroom             = measured_available - process_footprints - shared_gpu
8. if headroom >= required:  ACQUIRE heavy slot → run stage
   else:                      REFUSE → status=waiting_memory with explanation → backoff → re-measure
```

### 5.3 Rules

- **System safety reserve** is configurable, default ≈ 1.5 GB (`ESTIMATE`). It is lowered *only* by explicit user action with a warning.
- Diagnostics may **lower** the reserve/requirement model after real measurements; it may never raise the threshold past available memory.
- Estimates come from a per-stage table (§6) refined by benchmark data.
- Refusals are **not failures**: they are a distinct `waiting_memory` job state with a clear user-facing message and automatic backoff (e.g. 5 s → 15 s → 60 s cap).
- **Windows virtual memory is never the plan.** Swap is a symptom, not a strategy.
- If measurements are unavailable, the worker **refuses to run a heavy stage** rather than guessing.

### 5.4 User-facing message contract

> *Not enough free memory to start `<stage>`.*
> *Available: 640 MB · Required: ~1.9 GB (includes a 1.5 GB safety reserve for Windows).*
> *Close other applications — especially browser tabs and Ollama models loaded outside ClipForge — then choose **Retry**. Processing resumes from the last completed step.*

## 6. Per-stage memory classification

| Stage | Class | Dominant memory | Model/child resident |
| --- | --- | --- | --- |
| Source ingestion / upload | light | stream buffers | — |
| Media inspection (ffprobe) | light | negligible | ffprobe (short-lived) |
| Audio extraction | medium | ~200–500 MB | ffmpeg child |
| Transcription | **heavy** | Whisper model + audio chunks | **Whisper only** |
| Transcript normalization | light | transcript text | — |
| Hierarchical analysis | **heavy** | LLM weights + context | **Ollama only** |
| Highlight selection / ranking | **heavy** | LLM (still loaded) | Ollama |
| Editing instructions + social metadata | **heavy** | LLM | Ollama |
| Visual analysis / face tracking | medium | frame buffers (sampled) | OpenCV/MediaPipe child |
| EDL compilation | light | documents | — |
| Caption generation | light | ASS text | — |
| Effects compilation | light | documents | — |
| Preview rendering | medium | decoder buffers | ffmpeg child |
| Social metadata | light | text | — |
| Quality validation | light | documents | — |
| Final export | **heavy** | encoder buffers | ffmpeg child |

**Invariant:** Whisper and Ollama are never both resident. Verified explicitly (§7.3).

## 7. Safeguards

`STATUS: APPROVED — all twelve are MVP requirements`

### 7.1 Memory monitoring
Continuously sample available system memory and per-process RSS (worker, children, Ollama) at a configurable interval; record to a rolling in-memory window and persist stage-boundary snapshots.

### 7.2 Configurable memory thresholds
`SYSTEM_SAFETY_RESERVE_BYTES`, `STAGE_ESTIMATE_*` per stage, `MEMORY_SAMPLE_INTERVAL_MS`, `MEMORY_HARD_ABORT_RATIO`. All environment-driven with typed defaults.

### 7.3 Model lifecycle management
```
absent → loading → resident → unloading → verified_unloaded
```
- **Load:** only after preflight passes.
- **Unload:** `keep_alive=0` request (or supported Ollama lifecycle endpoint) after the AI block completes.
- **Verify:** re-query Ollama resident-model list; confirm the model is gone; record the verification. **The next heavy stage must not start until verification succeeds** or a bounded wait times out (then the worker halts with a clear error rather than proceeding into OOM risk).

### 7.4 Worker subprocess isolation
Every FFmpeg/ffprobe/Whisper/yt-dlp invocation runs as a child process with:
- `shell=False`, list argv,
- an explicit thread cap,
- a memory-aware timeout,
- process-group kill on cancellation,
- guaranteed cleanup of partial outputs on failure.

### 7.5 Preflight resource checks
Before a job starts and before each heavy stage: available RAM, free disk (must exceed estimated output × safety factor + reserve), FFmpeg capabilities, Ollama reachability, model presence, and encoder availability.

### 7.6 Disk space validation
Refuse to start a stage whose projected output would leave less than a configurable floor (default ≈ 5 GB, `ESTIMATE`). Warn well before the floor. Free space is re-checked before render.

### 7.7 Temporary file cleanup
`data/tmp/` is cleaned on worker startup, after each stage, and on cancellation. Stale files older than a configurable age are removed. Source media is never a cleanup target ([ADR-007](../decisions/007-non-destructive-editing.md)).

### 7.8 Bounded processing queues
Configurable `MAX_QUEUED_JOBS` and `MAX_CLIP_REQUESTS`. Over-limit submissions return a clear rejection instead of silently accumulating.

### 7.9 Graceful cancellation
Cooperative flag polled between stages and at FFmpeg progress callbacks; children receive terminate then kill; partial artifacts are removed or marked incomplete; the job lands in `cancelled`, never `completed`.

### 7.10 Checkpoint recovery
Each stage checkpoint writes its artifact and a `stage_runs` row atomically. On restart, `running` jobs are reconciled to their last checkpoint.

### 7.11 Out-of-memory handling
Distinguish three cases:
- **Preflight refusal** → `waiting_memory` (retryable, explained).
- **Child process dies with OOM / exit code** → classify as `ResourceError`, clean partials, retry once with a *lower* thread cap and reduced settings; then fail with guidance.
- **Worker-level memory pressure during a light stage** → abort the stage, release children, surface guidance.

Never silently continue after an OOM event.

### 7.12 CPU fallback
If a GPU path is ever detected as available but fails, fall back to the CPU path automatically and record the degradation — GPU is never required.

### 7.13 Resource-aware thread limits
`FFMPEG_THREADS`, `WHISPER_THREADS`, `OMP_NUM_THREADS`, and BLAS thread env are derived from `min(logical_threads - 2, profile_max, headroom_derived_cap)`. At least 2 logical threads are left for the OS and UI.

## 8. Benchmarking gate

`STATUS: APPROVED (procedure) · no results exist yet`

Defaults are **provisional until measured**. Required measurements:

| # | Metric |
| --- | --- |
| B1 | Peak system memory usage across the whole pipeline |
| B2 | Available memory before/after each stage |
| B3 | Model loading duration (Qwen3 1.7B, and 4B if installed) |
| B4 | Transcription speed (base, small) — realtime factor |
| B5 | Ollama inference speed (tokens/s) for structured prompts |
| B6 | Structured JSON validity rate across N samples |
| B7 | Highlight selection quality (human rating on samples) |
| B8 | English and Taglish transcription accuracy |
| B9 | Caption synchronization accuracy |
| B10 | 720p render duration for a 60 s clip |
| B11 | 1080×1920 render duration for a 60 s clip |
| B12 | CPU temperature / throttling where reliably measurable |
| B13 | Recovery correctness after cancellation and after failure |

**Procedure:** use **short authorized sample videos first** (e.g. 1–3 minutes). Never begin with a two-hour podcast. Store results in a benchmark record; update defaults and this document from data.

All figures in the documentation are `ESTIMATE` until a benchmark task in [TASKS.md](../TASKS.md) records a measurement.

## 9. Illustrative footprint model — `ESTIMATE`, NOT MEASURED

> This arithmetic explains *why* sequential execution was chosen. **It is a planning estimate only. It has not been verified and must not be cited as a result.**

| Component | Nominal footprint (estimate) |
| --- | --- |
| Qwen3 1.7B (q4) weights + KV cache at 2–4K ctx | ~1.2–1.8 GB |
| Faster-Whisper base INT8 | ~0.3–0.5 GB |
| FFmpeg 1080×1920 encode (streamed) | ~0.4–0.8 GB |
| FastAPI + worker Python processes | ~0.2–0.4 GB |
| Windows + browser (outside our control) | ~3–5 GB |

Sequential execution keeps the AI term from summing. Measured peak (B1) supersedes this table.

## 10. Failure scenarios

| Scenario | Detection | Response |
| --- | --- | --- |
| Free RAM below reserve at start | preflight | Refuse to start, explain, offer retry |
| RAM drops mid-stage | sampling + child OOM | Kill children, classify `ResourceError`, clean partials, retry once with lower threads, then fail with guidance |
| Disk below floor | preflight + pre-render check | Refuse stage; suggest freeing space or changing output profile |
| Whisper and Ollama both resident | lifecycle assertion | Block next heavy stage until unload verified; fail after bounded wait |
| FFmpeg missing `libass` | diagnostics | Fail preflight with actionable message (reinstall full build) |
| Ollama unreachable | health check | Fail the AI stage with retry; do not crash the worker |
| Queue beyond bound | admission control | Reject with a clear message |
| Child hangs | timeout | Terminate group, clean partials, mark stage failed |

## 11. Acceptance criteria

- [ ] Diagnostics report dedicated VRAM and shared memory as distinct values.
- [ ] Recommendations are derived from detected hardware only.
- [ ] No heavy stage starts without a passing dynamic memory preflight.
- [ ] A refused stage produces `waiting_memory` with a human-readable explanation and succeeds after memory frees.
- [ ] Whisper and Ollama are never simultaneously resident; unload verification is recorded.
- [ ] Peak system memory measured (B1) and recorded; this doc updated from the measurement.
- [ ] Two heavy stages never overlap (test in ADR-009 compliance).
- [ ] Free-disk preflight blocks a render that would exhaust storage.
- [ ] No documentation presents any unmeasured figure as fact.

## 12. Future improvements

Adaptive thresholds learned from historical stage peaks · thermal-aware thread scheduling · a benchmark dashboard in the diagnostics page · optional page-file headroom report (informational only).
