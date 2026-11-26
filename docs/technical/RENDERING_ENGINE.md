# Rendering Engine

`STATUS: PROPOSED (encoder settings) · APPROVED (FFmpeg mechanism, profiles)`

**Authority for:** FFmpeg invocation, filter-graph assembly, preview proxies, encoder settings, progress, and export validation.
Related: [ADR-008](../decisions/008-ffmpeg-rendering.md) · [EDITING_ENGINE.md](EDITING_ENGINE.md) · [RESOURCE_MANAGEMENT.md](RESOURCE_MANAGEMENT.md)

---

## 1. Purpose

Execute a validated EDL as a deterministic FFmpeg job on a CPU-only machine, with streaming I/O, bounded memory, cancellable progress, and reproducible output.

## 2. Environment (verified)

| Item | Value |
| --- | --- |
| FFmpeg | 9.0.1 full build (Gyan, WinGet) |
| `libass` | ✅ present — required for captions |
| `libx264` / `libx265` | ✅ present |
| `libvpx` | ✅ present |
| `nvenc` / `amf` / `qsv` | compiled in — **present but unverified on this iGPU** |
| GPU encode | **Not assumed.** `libx264` CPU is the only assumed path |

Diagnostics re-verify these at runtime ([RESOURCE_MANAGEMENT §3](RESOURCE_MANAGEMENT.md)); absence of `libass` is a hard preflight failure.

## 3. Render profiles

| Profile | Output | Use |
| --- | --- | --- |
| **preview_480p** | 480 × 854 | Interactive preview (default) |
| **vertical_1080** | 1080 × 1920 | Target final export (default) |
| **vertical_720** | 720 × 1280 | Lower-resource export option |

Shared settings (all configurable):

| Key | Proposed default | Notes |
| --- | --- | --- |
| `RENDER_VIDEO_CODEC` | `libx264` | CPU baseline |
| `RENDER_AUDIO_CODEC` | `aac` | |
| `RENDER_PRESET` | `veryfast` (preview `ultrafast`) | `ESTIMATE` — tune in benchmarks B10/B11 |
| `RENDER_CRF` | 21 (preview 28) | `ESTIMATE` |
| `RENDER_FPS` | source fps, capped at 30 | |
| `RENDER_THREADS` | `min(4, logical_threads − 2, headroom_cap)` | Hardware-aware |
| `RENDER_PIX_FMT` | `yuv420p` | Broad player compatibility |
| `RENDER_MOVFLAGS` | `+faststart` | Web playback |

**No GPU encoder is used unless diagnostics verify it works**, and any such path is opt-in per [RESOURCE_MANAGEMENT §7.12](RESOURCE_MANAGEMENT.md) (CPU fallback always available).

## 4. Filter graph assembly

Order (from [EDITING_ENGINE §5](EDITING_ENGINE.md)):

```
trim+concat source ranges
  → crop / pan (keyframed)
  → zoom (scaled, with easing)
  → subtitles=captions.ass (libass)
  → drawtext overlays (hook text)
  → scale + pad/crop to output size
  → encode
```

Audio:
```
atrim per range → concat → loudnorm → aac
```

**Construction rules:**
- Args are a **list** passed with `shell=False` — never string concatenation into a shell command.
- Paths are normalized and confined to the workspace; characters that could break argv parsing are rejected at validation.
- Filter fragments come only from templates with typed parameters. **Model output never becomes filter text.**
- The subtitle path is escaped per FFmpeg filter-argument rules.

## 5. Streaming and memory discipline

- Inputs read from disk with streaming decode; **no full-file loads, no whole-frame accumulation.**
- `-threads` and per-filter thread options bounded by the active profile and headroom.
- Only one FFmpeg process at a time (heavy-stage slot).
- Intermediate muxing writes to `data/tmp/`, then moves into place; partial outputs are removed on failure/cancel.
- Output written to a temporary file and **atomically renamed** after validation, so a half-written file is never mistaken for a finished render.

## 6. Progress and cancellation

- Run with `-progress pipe:1` and parse `out_time_us`, `frame`, `speed` into a progress percentage against EDL duration.
- Progress is written to the DB then pushed over SSE.
- Cancellation: terminate the process group → graceful wait → force kill → cleanup partials.
- Timeouts scale with clip duration and profile; a timeout is a failure, not a success.

## 7. Render flow

```mermaid
flowchart TB
    EDL[("edl_vN validated")] --> CHK["preflight<br/>RAM headroom · free disk · libass · threads"]
    CHK -->|fail| WAIT["waiting_memory / capability error<br/>explained to user"]
    CHK -->|pass| BUILD["build argv (list)"]
    BUILD --> TMP["write to data/tmp/render_xxx.mp4"]
    TMP --> EXEC["ffmpeg -progress pipe:1<br/>isolated child, thread-capped"]
    EXEC -->|progress| DB[(persist progress)]
    EXEC -->|cancel| KILL["terminate → cleanup → cancelled"]
    EXEC -->|exit≠0| FAIL["classify error, keep log, clean partial"]
    EXEC -->|exit 0| VAL["validate output"]
    VAL -->|fail| FAIL
    VAL -->|pass| RENAME["atomic rename into artifacts/"]
    RENAME --> DONE[("render.mp4")]
```

## 8. Export validation (stage 16)

| Check | Method |
| --- | --- |
| Container/streams parse | `ffprobe -show_streams` |
| Resolution ≥ requested | width/height comparison |
| Duration within tolerance of EDL | `± tolerance_ms` |
| Audio stream present and non-silent | stream check + sample |
| Decodable frames at head/middle/tail | decode probe |
| Non-zero size, playable | size + probe |
| Optional: hash recorded for caching | sha256 |

Failure returns a specific, actionable reason and retains the render log for diagnosis.

## 9. Performance expectations — `ESTIMATE ONLY`

No render benchmark exists yet. Requirements B10/B11 must produce real numbers for 720p and 1080×1920 60-second clips before these defaults are locked.

Consequences of CPU-only encoding to plan for:
- Preview must be fast enough for iteration → 480p + aggressive preset.
- Long exports may take minutes → honest progress, cancellable, resumable at the job level.
- Thread caps must leave headroom for the UI ([RESOURCE_MANAGEMENT §7.13](RESOURCE_MANAGEMENT.md)).

## 10. Failure scenarios

| Scenario | Response |
| --- | --- |
| Missing `libass` | Preflight hard fail with reinstall guidance |
| Out of memory mid-encode | Kill child, clean partials, retry once with fewer threads + lower preset, then fail |
| Disk fills during render | Preflight prevents most; mid-render → abort, clean partial, explain |
| Corrupt source segment | Fail with segment reference; allow re-import |
| Output unplayable | Validation fails, partial removed, log retained |
| Long render exceeds timeout | Cancellable; user informed of elapsed vs. expected (`ESTIMATE` until measured) |

## 11. Acceptance criteria

- [ ] `libx264` CPU path renders 1080×1920 without any GPU.
- [ ] Preview renders materially faster than final export (measured).
- [ ] No full-video load; memory stays within the gated budget (measured, B1).
- [ ] Cancellation leaves no partial file presented as complete.
- [ ] Same EDL + profile yields equivalent output across runs.
- [ ] Export validation rejects a wrong-resolution or silent-audio file.
- [ ] No command string is built by interpolating model output.

## 12. Future improvements

Verified hardware encoder path (AMF/QSV) behind a capability gate · two-pass loudness for finals · render caching by `(edl_version, profile)` · segment-level parallel encode **only** if a future profile proves it safe.
