# Vision Engine

`STATUS: PROPOSED (detector choice and thresholds) · APPROVED (fallback-first design)`

**Authority for:** frame sampling, face detection, speaker-aware framing suggestions, and the guaranteed center-crop fallback.
Related: [EDITING_ENGINE.md](EDITING_ENGINE.md) · [RESOURCE_MANAGEMENT.md](RESOURCE_MANAGEMENT.md) · [MVP_SCOPE.md](../MVP_SCOPE.md)

---

## 1. Purpose

Produce a stable 9:16 crop for a horizontal source **without** consuming scarce CPU/RAM, and without ever blocking the MVP's first working milestone.

**Design stance:** center-crop is a *guaranteed, always-available* baseline. Face tracking and speaker awareness are *improvements on top of it*, never prerequisites.

## 2. Constraints

- 7.3 GB RAM, 6C/12T laptop CPU, no GPU acceleration available.
- Vision runs **after** the AI block, with the LLM already unloaded.
- Must not decode the entire video; must not hold large frame buffers.
- Advanced speaker detection and large vision-language models are explicitly **not** MVP-blocking ([MVP_SCOPE §2](../MVP_SCOPE.md)).

## 3. Pipeline

```mermaid
flowchart TB
    SRC[("source.mp4")] --> SAMPLE["sample frames<br/>1–2 fps, highlight ranges only"]
    SAMPLE --> DET{"detector available<br/>and preflight passed?"}
    DET -->|no| CROP["center_crop<br/>(always works)"]
    DET -->|yes| DETRUN["lightweight detector<br/>isolated subprocess"]
    DETRUN --> TRACK["box tracking + smoothing"]
    TRACK --> CONF{"coverage & stability<br/>above threshold?"}
    CONF -->|no| CROP
    CONF -->|yes| SUG["framing suggestion<br/>(keyframes, active face)"]
    CROP --> EDL
    SUG --> EDL
```

## 4. Frame sampling (the main cost control)

- Sample only within **highlight source ranges**, never the whole video.
- Default sampling rate **1–2 fps** (`ESTIMATE`), configurable.
- Downscale sampled frames (e.g. 320 px wide) before detection — detectors don't need full resolution.
- Process frames **one at a time** in a child process; never accumulate frames in the worker.
- Cap total sampled frames per clip (`max_samples`), then degrade gracefully if exceeded.

## 5. Detector strategy

Adapter pattern with a strategy choice at runtime:

| Strategy | Implementation | Status |
| --- | --- | --- |
| `center_crop` | Pure geometry | **Baseline — always available** |
| `opencv_haar` / DNN-lite | OpenCV in child process | Fallback detector |
| `mediapipe_face` | MediaPipe face mesh | Preferred when it loads within memory budget |
| `speaker_aware` | Combine detected faces + transcript speaker cues | `PROPOSED`, non-blocking |
| VLM / diarization models | — | `FUTURE`, out of MVP scope |

**Selection order:** user manual crop → face_tracked (if detector healthy) → speaker_aware (if cues exist) → center_crop.

Detector load failures are **not errors** — they degrade to center-crop with a visible notice.

## 6. Tracking and smoothing

- Match detections across sampled frames by IoU/centroid proximity into tracks.
- Identify the **active** face using presence continuity and, where available, simple audio energy correlation (cheap heuristic — full diarization is out of scope).
- Smooth boxes with a median filter over a short window to avoid jitter; convert smoothed boxes to crop **keyframes**.
- Reject unstable tracks (high variance, box leaving frame) → fall back.
- Emit `fallback_used: true` and `confidence` into `vision.json` so the UI can report which mode produced the crop.

## 7. Framing rules for 9:16

Given a source `W×H` and target aspect 9:16:
1. Compute the largest 9:16 rect that fits inside the source (`crop_w = H × 9/16` when that fits).
2. Center it by default; then pan horizontally toward the active face box with a margin.
3. Keep the face box (with padding) inside the crop at all sampled points; if impossible, prioritize the upper portion (faces read better high in frame).
4. Vertical position: preserve headroom — do not cut the top of the head.
5. Keyframe the pan; if total pan travel is below threshold, use a static crop (cheaper and calmer).

## 8. Output contract — `vision.json`

```jsonc
{
  "mode": "face_tracked | speaker_aware | center_crop",
  "detector": "mediapipe | opencv | none",
  "sampling": { "fps": 1.5, "frames_sampled": 92, "frames_detected": 71 },
  "confidence": 0.74,
  "fallback_used": false,
  "active_track_id": "face_01",
  "boxes": [ { "t_ms": 0, "x": 700, "y": 180, "w": 420, "h": 420 } ],
  "keyframes": [ { "at_timeline_ms": 0, "x": 420, "w": 607 } ],
  "warnings": ["12 samples below detection confidence; interpolated"]
}
```

## 9. Failure scenarios

| Scenario | Response |
| --- | --- |
| Detector unavailable / import fails | `center_crop`, warning, pipeline continues |
| OOM while loading detector | Kill child, clean up, degrade to `center_crop` |
| No faces detected (screen share, b-roll) | `center_crop` |
| Unstable/jittery track | Smooth, then degrade if still unstable |
| Source has multiple people | Track dominant/most-stable; expose manual crop correction in the editor |
| Sampling exceeds frame budget | Use collected samples; interpolate; flag low confidence |
| Short clip with no clear subject | `center_crop` |

**None of these failures abort the pipeline.** Manual crop correction in the editor is always available.

## 10. Interfaces

```python
class FramingAnalyzer(Protocol):
    def available(self) -> bool: ...
    def analyze(self, source: Path, ranges: list[TimeRange], cfg: VisionConfig) -> VisionResult: ...
```

## 11. Acceptance criteria

- [ ] A clip with no detector available still exports a valid 9:16 video.
- [ ] Sampling never exceeds the configured frame budget.
- [ ] No stage decodes the full video or holds more than one frame buffer at a time.
- [ ] `vision.json` always states which mode and confidence produced the crop.
- [ ] Manual crop in the editor overrides automatic framing permanently (`user_adjusted`).
- [ ] Vision is never a blocker for the vertical-slice milestone.

## 12. Future improvements

True speaker diarization (when RAM allows) · lip-motion as a speaker cue · optical-flow stabilization · scene-aware reframing using PySceneDetect · optional VLM-based subject selection.
