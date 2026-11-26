# Edit Decision List (EDL) Specification

`STATUS: APPROVED — schema must be defined and frozen before the rendering engine is implemented`

**Authority for:** the EDL data contract, versioning, and validation rules.
Related: [ADR-006](../decisions/006-edit-decision-list.md) · [ADR-007](../decisions/007-non-destructive-editing.md) · [EDITING_ENGINE.md](EDITING_ENGINE.md) · [CAPTION_ENGINE.md](CAPTION_ENGINE.md)

---

## 1. Purpose

The EDL is the **single source of truth** for every editing intent: source segments, durations, timeline positions, cuts, crop, zooms, captions, caption corrections, audio adjustments, text overlays, effects, and output resolution.

The frontend editor and the rendering engine consume the **same validated contract**. A render cannot start without a valid EDL.

## 2. Example document

```jsonc
{
  "edl_version": 7,
  "schema_version": "1.0.0",
  "clip_id": "clip_01H...",
  "project_id": "prj_01H...",
  "parent_version": 6,
  "created_at": "2026-11-26T12:00:00Z",
  "created_by": "system|user",
  "edits_only": false,

  "source": {
    "media_id": "src_01H...",
    "path": "data/projects/prj_01H.../sources/podcast.mp4",
    "sha256": "…",
    "duration_ms": 4523000,
    "width": 1920, "height": 1080, "fps": 30.0,
    "audio_sample_rate": 48000, "audio_channels": 2
  },

  "timeline": {
    "target_duration_ms": 60000,
    "source_ranges": [
      { "range_id": "r1", "start_ms": 120500, "end_ms": 168200,
        "transcript_segment_ids": ["seg_0042", "seg_0043"] },
      { "range_id": "r2", "start_ms": 171000, "end_ms": 213400,
        "transcript_segment_ids": ["seg_0045"] }
    ],
    "timeline_ranges": [
      { "range_id": "r1", "timeline_start_ms": 0,     "timeline_end_ms": 47700 },
      { "range_id": "r2", "timeline_start_ms": 47700, "timeline_end_ms": 93400 }
    ],
    "silences_removed": [
      { "start_ms": 168200, "end_ms": 171000, "reason": "pause_gt_1200ms" }
    ],
    "jump_cuts": [ { "at_timeline_ms": 47700, "gap_ms": 110 } ]
  },

  "reframe": {
    "mode": "face_tracked | speaker_aware | center_crop | manual",
    "source_width": 1920, "source_height": 1080,
    "output_width": 1080, "output_height": 1920,
    "crop": { "x": 420, "y": 0, "w": 607, "h": 1080 },
    "keyframes": [ { "at_timeline_ms": 0, "x": 420, "w": 607 }, … ],
    "active_face_id": "face_01",
    "fallback_used": false,
    "user_adjusted": false
  },

  "zooms": [
    { "id": "z1", "timeline_ms": 12000, "duration_ms": 4000,
      "scale": 1.15, "target": { "x": 0.5, "y": 0.35 },
      "easing": "in_out_cubic", "trigger": "emphasis_word" }
  ],

  "captions": {
    "style": "punch_bold", "preset_version": "1.0",
    "language": "en|fil|mixed",
    "position": { "x": 0.5, "y": 0.78 },
    "segments": [
      { "cap_id": "c1",
        "text": "This changed how I edit.",
        "start_ms": 0, "end_ms": 3100,
        "word_ids": ["w_0001", "w_0002", "w_0003", "w_0004"],
        "emphasis": ["changed"],
        "animation": "pop_word",
        "user_edited": false }
    ]
  },

  "overlays": [
    { "id": "ov1", "kind": "hook_text", "text": "POV: your edits take 10 minutes",
      "start_ms": 0, "end_ms": 3000, "style": "hook_default" }
  ],

  "audio": {
    "normalization": "loudnorm", "target_lufs": -14,
    "silence_gate_db": -35, "music_duck": false, "gain_db": 0
  },

  "effects": {
    "enabled": ["jump_cuts", "smart_zoom", "silence_removal", "loudnorm"],
    "params": { "zoom_max_scale": 1.2, "min_segment_ms": 1500 }
  },

  "output": {
    "profile": "vertical_1080x1920",
    "width": 1080, "height": 1920, "fps": 30,
    "video_codec": "libx264", "audio_codec": "aac",
    "preset": "veryfast", "crf": 21, "threads": 3
  },

  "provenance": {
    "model": "qwen3:1.7b", "prompt_versions": { "highlight": "v3" },
    "generated_at": "2026-11-26T12:00:00Z",
    "ai_scores": { "hook": 0.78, "standalone": 0.81, … },
    "score_label": "editorial_estimate"
  },

  "warnings": [],
  "user_overrides": [ { "field": "captions.segments[0].text", "at": "…" } ]
}
```

> Sizes and timings above are illustrative sample data, **not** measured results.

## 3. Field reference

### 3.1 Identity and versioning
| Field | Rule |
| --- | --- |
| `edl_version` | Monotonic integer per clip; never reused |
| `schema_version` | Semver of the schema itself; migrations are additive-only in MVP |
| `parent_version` | Link to prior version; `null` for v1 |
| `created_by` | `system` (auto-generated) or `user` (manual edit) |
| Version storage | Immutable rows — history is never rewritten |

### 3.2 `source`
Immutable reference to an unmodified file: path inside the project workspace, `sha256`, duration, dimensions, fps, audio layout. The renderer re-verifies `sha256` (or mtime+size fast path) before export.

### 3.3 `timeline`
- `source_ranges` reference the **original media timeline**; `timeline_ranges` reference the **output timeline**.
- Ranges must be non-overlapping, ascending, and fully within source duration.
- `silences_removed` and `jump_cuts` are recorded so edits are auditable and reversible.
- `target_duration_ms` default **60 000** (configurable); bounds enforced by config (e.g. 30–90 s).

### 3.4 `reframe`
Exactly one mode active. `center_crop` is always legal; `face_tracked`/`speaker_aware` require `vision.json` evidence. `keyframes` express animated pan within the source crop. Output must be 9:16.

### 3.5 `zooms`
Rule-based origin (see [EDITING_ENGINE.md](EDITING_ENGINE.md)); `scale` bounded by `zoom_max_scale`; must stay within crop bounds.

### 3.6 `captions`
Every caption segment carries `word_ids` from the validated transcript. `user_edited: true` protects manual text from being regenerated by AI. Style presets are versioned so renders are reproducible.

### 3.7 `audio`, `effects`, `output`
Declared intent only — the renderer translates them into FFmpeg filter fragments using known templates.

### 3.8 `provenance`
Records model, prompt versions, scores, and the mandatory `editorial_estimate` label so scores are never presented as predictions.

## 4. Validation rules

`All must pass before any render. Violations are hard failures.`

| ID | Rule |
| --- | --- |
| V1 | `schema_version` supported by the running application |
| V2 | `edl_version` is the clip's current active version |
| V3 | `source.path` resolves inside the workspace; `sha256` matches or is verified against a recorded hash |
| V4 | All ranges within `[0, source.duration_ms]`; `start < end` everywhere |
| V5 | Source ranges ascending and non-overlapping |
| V6 | Timeline ranges ascending, non-overlapping, contiguous where `contiguous: true` |
| V7 | `abs(sum(timeline durations) − target_duration_ms)` within configured tolerance |
| V8 | Every `segment_id` / `word_id` exists in `transcript_v1.json` |
| V9 | Caption window ⊆ clip timeline; word timestamps monotonic within the caption |
| V10 | Reframe crop rectangle inside source bounds; output aspect ≈ 9:16 within tolerance |
| V11 | Zoom scale within `[1.0, zoom_max_scale]`; zoom stays within crop bounds |
| V12 | Output profile fields are from the allowed set (codec, preset, crf ranges) |
| V13 | Overlay text non-empty and length-bounded; no control characters |
| V14 | Provenance present when any AI-derived content exists; score label present when scores exist |
| V15 | No field contains a shell metacharacter sequence destined for argv construction (defense in depth) |
| V16 | Every user override targets an existing path in the document |

Validation is implemented once in `domain/edl/validators.py` and is the same code used by the API (write path) and the worker (pre-render).

## 5. Version lifecycle

```mermaid
flowchart LR
    V1["v1 (system)"] --> V2["v2 (user: caption fix)"]
    V2 --> V3["v3 (user: crop)"]
    V3 --> V4["v4 (system: style re-apply)"]
    V4 -. "active pointer" .-> P["active = v4"]
    V1 -. rollback .-> P
```

- Any mutation creates a new version; `active_edl_version` on the clip row moves forward.
- Rollback = move the pointer, then re-render.
- A version's render output is cacheable by `(edl_version, profile)`.

## 6. Interfaces

```python
class EdlRepository(Protocol):
    def get_current(clip_id: str) -> Edl: ...
    def create_version(clip_id: str, edl: Edl, created_by: str) -> Edl: ...
    def list_versions(clip_id: str) -> list[EdlSummary]: ...
    def activate(clip_id: str, version: int) -> None: ...

def validate_edl(edl: Edl, transcript: Transcript, source: SourceMeta) -> list[ValidationIssue]: ...
def compile_edl(ctx: CompilationContext) -> Edl: ...   # stage 14
```

## 7. Failure scenarios

| Scenario | Response |
| --- | --- |
| Invalid EDL at render | Hard fail before spawning FFmpeg; show the exact failing rule (V1–V16) |
| Source hash mismatch | Fail with "source changed since analysis"; offer re-analysis |
| Transcript missing for referenced IDs | Fail; offer re-validate from transcript |
| Schema version newer than app | Refuse to render; instruct to update |
| Partial/corrupt EDL file | Corrupt → delete derived cache, regenerate from prior valid version, notify |

## 8. Acceptance criteria

- [ ] Schema defined and contract-tested **before** renderer implementation.
- [ ] No render path exists that bypasses validation.
- [ ] TypeScript types are generated from the Pydantic schema (no hand-maintained duplicate).
- [ ] Two consecutive versions diff cleanly and identify exactly what changed.
- [ ] Every AI-derived field carries provenance; scores carry the estimate label.
- [ ] All 16 validation rules have at least one failing fixture test.

## 9. Future improvements

Keyframe easing curves per effect · multi-clip batch EDLs · an EDL diff viewer in the editor · import/export of simplified EDL interchange format.
