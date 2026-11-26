# Editor Workspace

`STATUS: PROPOSED (layout details) · APPROVED (capability boundary)**

**Authority for:** the editing workspace layout, panels, controls, and keyboard model.
Related: [UI_UX.md](UI_UX.md) · [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) · [EDL_SPECIFICATION.md](../technical/EDL_SPECIFICATION.md) · [CAPTION_ENGINE.md](../technical/CAPTION_ENGINE.md)

---

## 1. Capability boundary

The MVP editor supports **basic, non-destructive editing**:

- Trimming / segment boundaries
- Caption text correction, re-timing, styling, emphasis
- Crop and framing correction
- Effect toggles and simple parameters
- Metadata editing (title, description, hashtags, hook)
- Preview playback
- Version history + rollback

**Not a full nonlinear editor.** No multi-track timeline, no keyframe bezier editor, no multi-clip sequencing, no audio mixing desk. Those are `FUTURE` ([MVP_SCOPE](../MVP_SCOPE.md)).

## 2. Layout

```
┌──────────────────────────────────────────────────────────────┐
│ Header: ← Back to clips · clip title · score (estimate) ·    │
│         version v7 · dirty indicator · Save · Render preview  │
├───────────────────────────────────────┬──────────────────────┤
│                                       │  Panels (tabs)       │
│         Preview player                │  ─────────────────   │
│      (480p proxy default)             │  Captions | Crop |   │
│      portrait 9:16 frame              │  Effects | Meta |    │
│                                       │  Versions            │
├───────────────────────────────────────┤                      │
│ Timeline strip: source ranges,        │                      │
│ caption blocks, zoom/silence markers, │                      │
│ playhead                              │                      │
└───────────────────────────────────────┴──────────────────────┘
Status bar: memory · disk · model state · render status
```

- Player dominates; panels are a tabbed column (collapsible under ~1280 px).
- Timeline strip is **indicative**, not a full NLE timeline: it shows ranges and markers and supports selecting a block to edit its fields.

## 3. Panels

### 3.1 Captions
- List of caption lines with text, timing, and word alignment.
- Edit text inline (spellcheck on); timings adjustable by drag or numeric input.
- Style preset selector with live preview; color/size/position controls per preset.
- Emphasis word toggles.
- "Regenerate from transcript" (confirm — discards manual text edits).
- Validation warnings inline (overlap, too long, out of range).

### 3.2 Crop / Framing
- Preview with a draggable 9:16 crop rectangle over the source frame.
- Mode selector: `auto (face)` / `auto (speaker)` / `center` / `manual`.
- Manual override sets `user_adjusted` and disables automatic reframing (with a clear indicator and an "auto" reset).
- Numeric X/width inputs for precision; safe-area guide overlay.

### 3.3 Effects
Toggles with simple controls — each maps to an EDL `effects.enabled` entry:

| Control | Range |
| --- | --- |
| Silence removal | on/off + min pause length |
| Jump cuts | on/off + min segment length |
| Smart zoom | on/off + max scale |
| Loudness normalization | on/off + target LUFS |
| Caption animation | none / fade / pop / karaoke |
| Hook overlay | on/off + text + duration |

Disabled effects show no controls (progressive disclosure).

### 3.4 Metadata
- Hook (short, ≤ length cap)
- YouTube title / description
- Facebook Reels description
- Hashtags (chip input)
- All fields editable; provenance note shows which model produced the original text.
- Copy buttons per field and "copy all".

### 3.5 Versions
- Version list with timestamp, author (`system`/`user`), and change summary.
- Diff view summarizing what changed (e.g. "captions.segments[3].text").
- **Rollback** with confirmation → activates prior version → re-render required.

## 4. Preview and rendering

| Action | When | Output |
| --- | --- | --- |
| Play proxy | Immediate (existing 480p preview) | No render |
| **Render preview** | After edits | 480p preview re-render (job) |
| **Export** | Ready to publish | 1080×1920 (or 720×1280) |

- Show "re-render required" state when the EDL version is newer than the current preview.
- Renders run as jobs with progress; the editor stays usable.
- During render: progress bar + cancel; results land in Versions/Exports.

## 5. Save model

- Caption text, metadata, and toggles save immediately (optimistic) as a **new EDL version** per change batch (debounced), with a dirty indicator until confirmed.
- Destructive actions (discard changes, regenerate captions, rollback) require confirmation.
- Navigating away with unsaved changes prompts.

## 6. Keyboard model

| Key | Action |
| --- | --- |
| `Space` | Play / pause |
| `←` / `→` | Frame step |
| `Shift+←` / `Shift+→` | 1 second |
| `Home` / `End` | Clip start / end |
| `C` | Focus caption panel |
| `K` | Crop panel |
| `E` | Effects panel |
| `M` | Metadata panel |
| `R` | Render preview |
| `Ctrl+Z` / `Ctrl+Shift+Z` | Undo / redo (UI-level edit stack) |
| `Esc` | Deselect / close panel / cancel drag |
| `?` | Shortcut help |

All actions also reachable by mouse; shortcuts are discoverable via `?`.

## 7. Accessibility

- Sliders and crop handles are keyboard-adjustable with `aria-valuetext`.
- Caption list is a proper listbox; edits announced via live region on save.
- Focus order follows visual order; panels trap focus only inside modals.
- Reduced-motion respected (no preview scrub animation).

## 8. Validation in the UI

Blocking issues (must fix before render) shown inline, referencing EDL rules:

- Caption overlapping the clip end → "Caption extends past the clip."
- Crop outside source bounds.
- Zero-length range after trim.

Non-blocking warnings (render proceeds): fallback framing in use, `ai_degraded`, style fallback.

## 9. Future improvements

Multi-clip sequences · true multi-track timeline · keyframe curve editor · side-by-side before/after · caption find & replace · audio waveform view · per-platform framing presets.
