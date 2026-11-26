# Editing Engine

`STATUS: PROPOSED (rules and thresholds) · APPROVED (deterministic execution model)`

**Authority for:** how an EDL becomes deterministic edit operations — silence removal, jump cuts, smart zooms, reframe application, effects compilation.
Related: [EDL_SPECIFICATION.md](EDL_SPECIFICATION.md) · [RENDERING_ENGINE.md](RENDERING_ENGINE.md) · [CAPTION_ENGINE.md](CAPTION_ENGINE.md) · [VISION_ENGINE.md](VISION_ENGINE.md)

---

## 1. Purpose

The editing engine is **deterministic**: same EDL + same source + same profile → same output. AI proposes intent; this engine translates validated EDL fields into concrete FFmpeg operations using **known templates**. No model-generated string ever becomes a command.

## 2. Principles

1. **Non-destructive** — reads source, writes new output ([ADR-007](../decisions/007-non-destructive-editing.md)).
2. **Simple and reliable first** — the MVP prioritizes rules that are predictable over rules that are clever.
3. **No mid-sentence cuts** — cut points snap to transcript/silence boundaries.
4. **Bounded visual noise** — zooms and jump cuts are restrained; over-editing hurts retention.
5. **Graceful degradation** — if vision fails, center-crop still produces a valid vertical clip.

## 3. Operation registry

Effects are registered, versioned, and toggled through the EDL `effects.enabled` list — this is the **effects registry** pattern.

| Effect ID | Rule | EDL source | Priority for MVP |
| --- | --- | --- | --- |
| `silence_removal` | Cut pauses longer than threshold | `timeline.silences_removed` | **P0 (must)** |
| `jump_cuts` | Close small gaps at cut points | `timeline.jump_cuts` | **P0 (must)** |
| `reframe_vertical` | Crop/pan to 9:16 | `reframe` | **P0 (must)** |
| `loudnorm` | EBU R128 loudness normalization | `audio` | **P0 (must)** |
| `captions` | Burn styled ASS subtitles | `captions` | **P0 (must)** |
| `hook_overlay` | On-screen hook text | `overlays` | **P0 (must)** |
| `smart_zoom` | Rule-based scale-in on emphasis | `zooms` | **P1 (should)** |
| `punch_scale` | Subtle emphasis pop on keywords | `zooms` | P2 (nice) |
| `speed_ramp` | Minor speed adjustment | — | P2 / `FUTURE` |
| `transitions` | Crossfade between ranges | — | `FUTURE` |

Each registry entry declares: ID, version, applicable EDL fields, FFmpeg template, validation hook, and whether it is `heavy` (affects render time).

## 4. Rules

### 4.1 Silence removal
- **Detection** combines silence with transcript evidence: an interval is a cut candidate when RMS/voice-activity is below `silence_gate_db` **and** it exceeds `silence_min_ms` (default ~800 ms `ESTIMATE`).
- Never cut inside a word; boundaries snap to word timestamps.
- Keep a small buffer (`silence_pad_ms`, ~120 ms) so speech doesn't startle.
- Cut list is written to the EDL so the decision is auditable and reversible.

### 4.2 Jump cuts
- Applied at declared cut points to close micro-gaps.
- Consecutive cuts must leave `min_segment_ms` (default 1500 ms `ESTIMATE`) of visible content — prevents strobing.
- Cut positions snap to the nearest word boundary.

### 4.3 Smart zoom (rule-based, not AI-generated)
Deterministic triggers only:
| Trigger | Behavior |
| --- | --- |
| Emphasis word in caption plan | scale to `emphasis_scale` for the word's duration |
| Start of a highlight | brief scale-in over `zoom_in_ms` |
| Punchline / conclusion segment (from EDL) | hold `punch_scale` until segment end |
| No trigger within `zoom_min_gap_ms` | no zoom — restraint by default |

Constraints: `1.0 ≤ scale ≤ zoom_max_scale` (default 1.2), `easing` from a fixed set, pan target stays inside the crop window, and total zoomed duration ≤ a configurable fraction of the clip.

### 4.4 Reframe application
Order of authority (see also [VISION_ENGINE.md](VISION_ENGINE.md)):
```
manual user crop  >  face_tracked keyframes  >  speaker_aware  >  center_crop (always available)
```
- Manual override sets `user_adjusted: true`, which suppresses automatic reframing on later pipeline runs.
- Keyframed pan is expressed as per-frame crop offsets, smoothed to avoid jitter (median filter over detected boxes).

### 4.5 Audio
- `loudnorm` two-pass where time permits, single-pass for preview.
- Silence gate applied consistently with §4.1 so audio and timeline agree.
- No music/ducking in MVP unless configured.

### 4.6 Overlays
Hook text drawn via `drawtext`/`subtitles` from validated strings with length limits; font path resolved from a known font directory, never from user/model-supplied paths.

## 5. Compilation flow

```mermaid
flowchart TB
    EDL[("edl_vN.json")] --> VAL{"validate<br/>(V1–V16)"}
    VAL -->|fail| ERR["render refused<br/>show failing rule"]
    VAL -->|pass| OPS["resolve enabled effects"]
    OPS --> REG["effects registry lookup<br/>template + params"]
    REG --> VF["video filter chain"]
    REG --> AF["audio filter chain"]
    VF --> FG["final filtergraph (argv list)"]
    AF --> FG
    FG --> FF["ffmpeg subprocess<br/>streamed, thread-capped"]
    FF --> OUT[("render.mp4")]
```

- The filter graph is built as a **list of strings** from templates; parameters are typed, bounded, and escaped by construction.
- Video chain order: `trim/segment concat → crop/pan → zoom → captions → overlays → scale/pad to output → encode`.
- Audio chain: `atrim per range → concat → loudnorm → encode`.

## 6. Preview vs final

| Aspect | Preview (480p) | Final (1080×1920 / 720×1280) |
| --- | --- | --- |
| Purpose | Fast iteration, timing checks | Publication |
| Scale | 480×854 | per profile |
| Encoder settings | fast preset, higher CRF | configured preset/CRF |
| Threads | lower cap | profile cap |
| Captions | rendered (must check sync) | rendered |
| Zoom/effect fidelity | full rules (cheap) | full rules |

Preview must be **visually faithful in timing and caption content**; only resolution/bitrate differ.

## 7. Determinism requirements

- Same EDL version + profile → byte-comparable output modulo encoder metadata (verified by output hash comparison in tests, allowing documented timestamps variance).
- No wall-clock or random inputs in rendering.
- Non-deterministic AI output never reaches this engine — only the compiled EDL does.

## 8. Failure scenarios

| Scenario | Response |
| --- | --- |
| Enabled effect not in registry | Validation error naming the effect |
| Effect params out of bounds | Clamp or reject with message (configurable; default reject) |
| Cut list produces an empty/zero-length range | Reject with rule reference |
| Zoom exceeds crop bounds | Clamp to bounds + record warning |
| Vision absent, `face_tracked` requested | Auto-degrade to `center_crop`, set `fallback_used: true`, notify user |
| Render takes longer than timeout | Progress-aware cancellation; no partial marked complete |

## 9. Acceptance criteria

- [ ] Two runs of the same EDL produce equivalent output.
- [ ] No cut lands mid-word (checked against word timestamps in tests).
- [ ] Disabling an effect in the EDL changes output and nothing else.
- [ ] Center-crop path always yields a valid 9:16 clip when vision fails.
- [ ] Every effect in the registry has a template + validation hook + test.
- [ ] No code path interpolates model output into a command string.

## 10. Future improvements

Speed ramps · crossfades · beat-aware pacing · richer emphasis rules from Caption Director output · effect presets as named styles.
