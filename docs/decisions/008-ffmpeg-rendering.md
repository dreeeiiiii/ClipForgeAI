# ADR-008: FFmpeg as the Rendering Engine

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §7, §8 |

## Context

Actual media manipulation must be deterministic and executed by Python + FFmpeg, never by an LLM. The engine must support reframing, cropping, captions, zooms, jump cuts, silence removal, audio normalization, preview proxies, and MP4 export on a CPU-only machine.

Detected on the target machine: **FFmpeg 9.0.1 full build (Gyan)** with `libass`, `libx264`, `libx265`, `libvpx` compiled in. Hardware encoders (`nvenc`, `amf`, `qsv`) are present in the build but **unverified on the AMD iGPU**.

## Decision

**FFmpeg is the single deterministic editing and rendering engine.** Python assembles and validates a filter graph; FFmpeg executes it as an isolated child process.

- **CPU `libx264` is the assumed encoder on every default path.** Hardware encoders are opt-in only after runtime capability verification.
- **Streaming/disk-based processing:** inputs are read from disk; no full-file or full-decode-to-RAM loads. `-threads` is configurable and defaults to a hardware-aware value.
- **Preview proxy default 480p** (480×854); **export default 1080×1920**, with **720×1280** as a lower-resource option.
- Captions are rendered by **libass** from generated ASS subtitles.
- All FFmpeg arguments are constructed as a **list passed to `subprocess` with `shell=False`** — never string interpolation, never `shell=True`.
- Render progress is parsed from FFmpeg's `-progress` pipe for cancellation and percentage reporting.
- Every invocation is logged (redacted) so failures are reproducible.

## Consequences

### Positive
- Battle-tested, deterministic, cross-platform; one tool covers decode, filter, subtitle, and encode.
- Subprocess isolation means its memory is fully reclaimed after each stage — critical on 7.3 GB.
- Filter graph is a pure function of the EDL, making rendering testable and cacheable.

### Negative
- FFmpeg filter expressions are low-level; non-trivial zoom/pan animation needs careful expression building.
- Command-line debugging is less pleasant than a library API — mitigated by logged, reproducible commands.
- CPU-only encoding makes 1080×1920 export slow (`ESTIMATE` to be measured in Phase 5).

### Risks
- **Build capability drift.** If FFmpeg is reinstalled without `libass`, captions silently fail. Mitigation: startup capability probe in diagnostics and a hard preflight failure.
- **Unsafe argument construction** could allow injection. Mitigation: list-form argv, strict allow-listing of filter templates, and input validation (see [SECURITY.md](../technical/SECURITY.md)).
- **Long encode blocking cancellation.** Mitigation: `-progress` parsing, process-group termination, and staged rendering for previews.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| GPU hardware encoding by default | Unverified on this iGPU; must not be assumed available |
| moviepy / OpenCV VideoWriter | Slower, weaker filter graph, worse subtitle support |
| GStreamer | Much steeper integration and Windows packaging cost |
| Remotion / browser rendering | Node/Chromium footprint plus poor long-video performance on this hardware |
| GPU-composited compositing (Vulkan/Qt) | Out of scope, heavy, unnecessary for MVP |

## Compliance

- All FFmpeg calls go through `adapters/ffmpeg_renderer.py` with list-form argv and `shell=False`.
- No filter graph may be built from raw model-generated strings; only from validated EDL fields via known templates.
- Startup diagnostics verify `libass` and `libx264` presence and record encoder availability.

## Related

[ADR-006](006-edit-decision-list.md) · [ADR-010](010-low-resource-sequential-processing.md) · [technical/RENDERING_ENGINE.md](../technical/RENDERING_ENGINE.md) · [technical/SECURITY.md](../technical/SECURITY.md)
