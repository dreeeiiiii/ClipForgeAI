# Caption Engine

`STATUS: PROPOSED (styles and animation rules) · APPROVED (ASS/libass mechanism)`

**Authority for:** caption generation from word timestamps, ASS subtitle construction, style presets, animation, and synchronization guarantees.
Related: [EDL_SPECIFICATION.md](EDL_SPECIFICATION.md) · [EDITING_ENGINE.md](EDITING_ENGINE.md) · [RENDERING_ENGINE.md](RENDERING_ENGINE.md)

---

## 1. Purpose

Turn validated word-level transcript timings into readable, animated, style-consistent captions that render correctly at 1080 × 1920 through libass — on a CPU-only machine.

## 2. Why ASS + libass

- Real animation (pop, fade, karaoke wipe) without a GPU compositing pass.
- Vector-scaled rendering stays crisp at export resolution.
- Text is data in a file → **caption edits are cheap**: regenerate the `.ass`, re-render the clip, no re-transcription.
- libass confirmed present in the installed FFmpeg 9.0.1 full build (verified by probe).

## 3. Processing flow

```mermaid
flowchart LR
    TR[("transcript_v1.json<br/>word_ids + timestamps")] --> SEG["caption segmentation"]
    PLAN["CaptionDirector plan<br/>(emphasis, style, animation)"] --> SEG
    SEG --> LINES["caption lines<br/>2–6 words / ≤ max_chars"]
    LINES --> TIMING["align to word timings<br/>± lead/trail padding"]
    TIMING --> STYLE["apply style preset"]
    STYLE --> ASS["captions.ass"]
    ASS --> RENDER["burn via subtitles filter"]
    EDL --> SEG
```

### 3.1 Segmentation rules
- Group words into lines of **2–6 words** and ≤ `max_chars` (default ~22 `ESTIMATE`), breaking at punctuation or natural phrase boundaries.
- Never split a word; never split across a removed silence boundary.
- Line duration ≥ `min_caption_ms` (~600 ms `ESTIMATE`); merge micro-captions.
- Speaker change or scene cut forces a new caption when known.

### 3.2 Timing
- Start = first word `start − lead_ms` (default 80 ms), end = last word `end + trail_ms` (default 120 ms).
- Adjacent captions must not overlap; if they would, clamp to the midpoint.
- Must fall inside the clip's timeline window.
- `user_edited: true` captions keep their manual text and timings against regeneration.

## 4. Style presets

`Style presets are versioned so renders are reproducible.`

| Preset ID | Character | Use |
| --- | --- | --- |
| `punch_bold` | Heavy sans, uppercase, thick outline, emphasis word pops in accent color | Default, high-energy hooks |
| `clean_minimal` | Medium weight, white with subtle shadow, modest size | Educational / calm content |
| `word_by_word` | Karaoke-style reveal synced to words | Fast-paced shorts |
| `boxed` | Solid rounded box behind text, high contrast | Busy backgrounds |
| `outline_heavy` | Very thick outline, no box, maximum legibility | Any background |

**Shared defaults:** position `y = 0.78` of frame (safe area above platform UI), centered, `PlayResX/Y` set to output resolution, font sized relative to output height so 720p and 1080p look identical in proportion.

### Filipino / Taglish considerations
- Font selection must cover full Latin + extended characters used in Filipino orthography.
- Long Tagalog compounds → tighter `max_chars` and line-break tolerance at hyphens/spaces.
- Mixed-language strings are passed through unchanged; no transliteration.

## 5. Animation rules

| Animation | Mechanism | Cost |
| --- | --- | --- |
| `pop_word` | `\t()` scale on emphasized word via `{\fad}` + `\fscx/\fscy` | Cheap |
| `fade_in` | `\fad(120,80)` | Cheapest |
| `karaoke_wipe` | `\k`/`\K` tags from word timings | Cheap |
| `slide_up` | `\move` limited vertical travel | Cheap |

- Default: **`fade_in` for lines, `pop_word` for emphasis words only.** Restraint keeps rendering fast and reading easy.
- Emphasis comes from the Caption Director plan; if absent, no pop.
- Every animation must be visually stable at 30 fps and must not obscure the speaker's face (position is validated against the reframe box).

## 6. Generation inputs

```python
class CaptionPlan(BaseModel):
    language: Literal["en", "fil", "mixed", "auto"]
    style_id: str
    preset_version: str
    emphasis_word_ids: list[WordId] = []
    animation: Literal["none", "fade_in", "pop_word", "karaoke_wipe"]
    max_chars: int
    position: Position
```

The plan comes from the AI (stage 10) or from user settings; **the renderer never trusts raw model text timing** — timing always derives from `word_ids`.

## 7. Correction and customization (editor)

User edits write a new EDL version:
1. **Text correction** — fix a mis-transcribed word; timings preserved.
2. **Re-time** — drag caption boundaries within the clip window.
3. **Style change** — swap preset, color, size, position.
4. **Emphasis change** — toggle emphasized words.
5. **Regenerate from transcript** — discards `user_edited` flags (confirmed action).

Any of these changes invalidates **only** stages 14–16 (see [PROCESSING_PIPELINE §6](PROCESSING_PIPELINE.md)).

## 8. Validation

| ID | Rule |
| --- | --- |
| C1 | Every caption references existing `word_ids` |
| C2 | `start < end`, monotonic, non-overlapping |
| C3 | Caption ⊆ clip timeline |
| C4 | Text length ≤ `max_chars` unless user-overridden |
| C5 | Font resolves to an installed, glyph-capable font |
| C6 | `PlayResX/Y` equals output resolution |
| C7 | Position keeps text inside safe area |
| C8 | ASS parses (round-trip parse test in the test suite) |

## 9. Failure scenarios

| Scenario | Response |
| --- | --- |
| Font missing | Preflight failure naming the font; fall back to a bundled safe font with a warning |
| libass absent in FFmpeg | Preflight hard failure with install guidance |
| Word timings invalid | Fail at EDL validation (V8/V9), not during render |
| Emphasis IDs missing | Render without pops; record warning |
| Overlapping captions from bad timings | Clamp; record warning |
| Text with ASS special chars (`{`, `}`) | Escape on write so codes can't be injected |

## 10. Acceptance criteria

- [ ] Captions are word-synchronized within a configurable tolerance (measured, not assumed — benchmark B9).
- [ ] Text is legible at phone size at 1080×1920 and at 720×1280.
- [ ] Editing a caption re-renders without re-transcription or AI calls.
- [ ] Filipino text renders without missing glyphs.
- [ ] ASS special characters never become override codes.
- [ ] Style presets are versioned and reproducible.

## 11. Future improvements

Bilingual caption tracks · per-platform safe-area presets · auto-abbreviate long compound words · caption style import/export · a live caption preview in the editor.
