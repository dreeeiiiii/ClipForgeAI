# ADR-010: Low-Resource Sequential Processing Architecture

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` by owner 2026-11-26; numeric thresholds and model selections remain benchmark-dependent |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Hardware probe of the target machine, project brief §8/§22 |

## Context

An earlier plan assumed 32 GB RAM and an 8–12 GB discrete GPU. **That baseline was wrong.** Direct inspection of the target machine found:

| Item | Verified value |
| --- | --- |
| CPU | AMD Ryzen 5 5500U — 6 physical / 12 logical, 15 W laptop APU |
| RAM | 8 GB installed, **~7.3 GB usable**, **~0.7 GB available at inspection** |
| GPU | AMD Radeon Graphics (**integrated**), shared memory, **no CUDA, no dedicated VRAM** |
| Storage | ~115 GB free on C: |
| FFmpeg | 9.0.1 full build (`libass`, `libx264` present) |
| Ollama | installed; `qwen3:8b` (5.2 GB) and `qwen3-coder` (18 GB) present; **Qwen3 1.7B not installed** |

Under these conditions, a design that runs Whisper and an LLM concurrently, or that trusts a fixed 6 GB budget, can terminate the process or thrash Windows into unusability. Virtual memory is not an acceptable plan for insufficient physical RAM.

A preliminary planning estimate of ~2.6 GB peak usage was produced by summing nominal footprints. **It has not been measured and is not a guarantee.**

## Decision

Adopt a **resource-aware sequential processing architecture** as a first-class architectural constraint.

### 1. One heavy stage, always
Stages execute strictly in sequence; only one heavy stage is resident at any moment. Extends [ADR-009](009-single-worker-concurrency.md).

Approved pipeline order:

```
import source → extract audio → load transcription model → transcribe →
persist transcript → release transcription model →
load Ollama model → analyze transcript chunks → select & rank highlights →
generate editing instructions + social metadata → persist validated AI outputs →
unload Ollama model → lightweight visual analysis → compile EDL →
render video → validate & export
```

### 2. Dynamic system-wide memory management (replaces fixed budgets)
Before each heavy stage:

1. Measure currently available physical memory.
2. Estimate the stage's requirement.
3. Account for **all** consumers: API, worker, Ollama, FFmpeg, child processes, and shared GPU memory.
4. Reserve headroom for Windows and other applications — configurable initial **system safety reserve ≈ 1.5 GB** (`ESTIMATE`, subject to benchmarking).
5. If the check fails: **pause**, record `waiting_memory`, present a clear user-facing explanation, back off, and re-measure.
6. Only on success, acquire the heavy slot and run.

A fixed 6 GB worker allowance is explicitly **rejected as unsafe on this machine**. Windows virtual memory is never the fallback plan.

### 3. Isolated subprocesses for memory reclamation
Whisper, FFmpeg, ffprobe, and yt-dlp run as child processes that exit after use, so their memory is actually returned. AI model residency is controlled explicitly: load → use → **unload via Ollama `keep_alive` / lifecycle controls → verify unloaded** → next stage.

**Two heavy AI models must never be resident simultaneously.**

### 4. Streaming and disk-based media
No whole-video loads. Media is decoded and written in streams; intermediate artifacts live on disk and are addressed by path.

### 5. Model and settings defaults
- LLM: **Qwen3 1.7B quantized** (`PROPOSED`); Qwen3 4B optional after benchmark; 8B and `qwen3-coder` are non-defaults and must not be deleted without owner permission.
- Context window **2048–4096 tokens**; short specialized prompts; structured JSON; bounded retries (default 2); sequential requests; non-thinking mode where supported.
- Transcription: Faster-Whisper **base multilingual INT8**, configurable threads; **small** as optional upgrade; `large-v3` is *not* assumed to run efficiently here.
- Rendering: CPU `libx264`, configurable threads, 480p preview proxy, export 1080×1920 (720×1280 option).

### 6. Three hardware-aware profiles
| Profile | Target | AI model | Whisper | Notes |
| --- | --- | --- | --- | --- |
| **Low-resource** | **This machine (primary MVP target)** | Qwen3 1.7B | base INT8 | 1 heavy stage, 1 AI request, small chunks, 480p preview, lightweight vision, thread caps |
| Balanced | Future 16 GB upgrade | Qwen3 4B or better (benchmark) | small | Larger context, higher-quality vision |
| Performance | Future hardware | Larger models | larger | Advanced speaker detection, **verified** GPU acceleration, safe concurrency |

All profiles are configurable; the low-resource profile remains the MVP default.

### 7. Benchmarking gate
Model and rendering defaults are locked **only after** measuring: peak system memory, available memory before/after each stage, model load time, transcription speed, Ollama inference speed, structured-JSON reliability, highlight quality, English/Taglish accuracy, caption sync, 720p and 1080p render duration, CPU temperature where reliably measurable, and recovery after cancellation or failure.

**Short authorized sample videos first — never start with a two-hour podcast.** Every figure stays labeled `ESTIMATE` until measured.

## Consequences

### Positive
- Predictable survival on 7.3 GB with no reliance on swap.
- Failures are legible: a memory refusal is explained, not an OOM crash.
- Stage boundaries double as cache and checkpoint boundaries, so work is never wasted.
- Profiles give an upgrade path when hardware changes, without redesign.

### Negative
- Sequential execution makes the full pipeline slow; total wall-clock time is the main UX cost of this hardware.
- Frequent model load/unload adds seconds per stage transition.
- Dynamic measurement introduces variance — results depend on what else is running.
- Implementing memory gating and measurement adds real engineering effort.

### Risks
- **Measured peaks exceed estimates.** Mitigation: benchmarks run early (Phase 1 diagnostics + Phase 4/5 gates) and thresholds are revised from data, not guesses.
- **Available RAM as low as 0.7 GB** while other apps run. Mitigation: preflight refuses to start rather than crashing; the UI explains and offers retry.
- **Installed 8B/18 GB models may be selected by mistake.** Mitigation: defaults, explicit confirmation for large models, and a warning in settings.
- **CPU thermal limits on a 15 W APU** may degrade sustained throughput. Mitigation: configurable thread caps and temperature monitoring where reliably measurable.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Fixed 3.5 GB soft / 6 GB hard budget | Unsafe on a machine that showed 0.7 GB free; static budgets cannot see concurrent consumers |
| Parallel heavy stages for speed | Directly contradicts hardware reality and the approved single-slot design |
| GPU-first inference/encoding | No discrete GPU; CUDA unavailable; iGPU encoder support unverified |
| Rely on Windows virtual memory | Causes thrashing and apparent hangs; unacceptable as a design assumption |
| Cloud offload for heavy stages | Violates local-first (ADR 002) |
| Qwen3 8B default | Leaves insufficient headroom with OS + FFmpeg resident |

## Compliance

- Every `heavy` stage performs a preflight memory check before acquiring the slot; a failed check sets `waiting_memory` with a human-readable message.
- No code path loads two heavy AI models at once; unload is issued and **verified** between transcription and LLM stages.
- No fixed memory budget constant is used as a safety guarantee; thresholds are computed from live measurements.
- All performance figures in docs carry `ESTIMATE` until a benchmark task in [TASKS.md](../TASKS.md) records a measurement.
- The low-resource profile is the default in configuration and in documentation.

## Related

[ADR-005](005-ollama-provider.md) · [ADR-008](008-ffmpeg-rendering.md) · [ADR-009](009-single-worker-concurrency.md) · [technical/RESOURCE_MANAGEMENT.md](../technical/RESOURCE_MANAGEMENT.md) · [technical/PROCESSING_PIPELINE.md](../technical/PROCESSING_PIPELINE.md) · [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md)
