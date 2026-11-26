# Design System

`STATUS: PROPOSED (values subject to visual tuning) · APPROVED (usage rules)`

**Authority for:** tokens, palette, typography, spacing, components, and interaction patterns.
Related: [UI_UX.md](UI_UX.md) · [EDITOR_WORKSPACE.md](EDITOR_WORKSPACE.md)

---

P1-06 creates the shell tokens and shadcn-style button only. Primary action color is tuned to #7440D8 for readable white button text; other components remain planned. No remote fonts/assets are loaded.

## 1. Foundations

Implemented with **Tailwind CSS + shadcn/ui** (Radix primitives). Tokens live as CSS variables and Tailwind theme entries so a token change propagates everywhere.

## 2. Color

### Base (dark)
| Token | Hex (proposal) | Usage |
| --- | --- | --- |
| `background` | `#0B0B12` | App background |
| `surface-1` | `#12121C` | Cards, panels |
| `surface-2` | `#1A1A28` | Raised surfaces, inputs |
| `border` | `#2A2A3C` | Dividers, outlines |
| `border-strong` | `#3A3A52` | Focused/active outlines |

### Text
| Token | Hex | Usage |
| --- | --- | --- |
| `foreground` | `#F5F5FA` | Primary text (≥7:1) |
| `muted-foreground` | `#A0A0B8` | Secondary text (≥4.5:1) |
| `subtle-foreground` | `#6E6E88` | Tertiary/meta (non-essential only) |

### Accent (purple)
| Token | Hex | Usage |
| --- | --- | --- |
| `primary` | `#8B5CF6` | Primary actions, active nav, focus |
| `primary-hover` | `#7C4DEF` | Hover |
| `primary-soft` | `rgba(139,92,246,0.14)` | Selected rows, active chips |
| `accent-2` | `#C084FC` | Highlights, graph accents |

### Semantic
| Token | Hex | Meaning |
| --- | --- | --- |
| `success` | `#34D399` | Completed |
| `warning` | `#FBBF24` | `waiting_memory`, degraded, fallback |
| `destructive` | `#F87171` | Failed, destructive actions |
| `info` | `#60A5FA` | Informational notices |

**Rules:** accent is for *action and focus*, not decoration. Status never relies on color alone (pair with icon + text). Text over video uses an outline/shadow, not a flat color.

## 3. Typography

| Role | Proposed font | Notes |
| --- | --- | --- |
| UI | Inter (or system UI stack) | Weights 400/500/600/700 |
| Mono | JetBrains Mono / ui-monospace | Logs, timings, IDs |
| Caption (in video) | Determined by [CAPTION_ENGINE](../technical/CAPTION_ENGINE.md) presets | Must support Filipino glyphs |

Scale (desktop-first):

| Token | Size / line-height | Use |
| --- | --- | --- |
| `display` | 32 / 1.2 | Page titles |
| `h1` | 24 / 1.3 | Section headers |
| `h2` | 18 / 1.4 | Card titles |
| `body` | 14 / 1.6 | Default |
| `small` | 12 / 1.5 | Meta, labels |
| `micro` | 11 / 1.4 | Badges, chips |

Tabular numerals for durations, percentages, and scores.

## 4. Spacing, radius, elevation

- **Spacing:** 4 px base → 4/8/12/16/24/32/48/64. Panels use 16–24; dense editor rows use 8–12.
- **Radius:** `sm 4` · `md 8` (default) · `lg 12` · `full` for pills/avatars.
- **Elevation:** prefer borders over heavy shadows; modals use one shadow level; no nested floating cards.

## 5. Component inventory (shadcn/ui based)

| Component | Notes |
| --- | --- |
| Button | `primary` / `secondary` / `ghost` / `destructive`, sizes `sm/md/lg`, loading state |
| Input, Textarea, Select | Labeled, error + hint slots |
| Slider | Editor crop/zoom/audio; keyboard steps; `aria-valuetext` |
| Dialog / AlertDialog | Destructive confirmations |
| DropdownMenu, ContextMenu | Clip actions |
| Tabs | Editor panels, settings sections |
| Toast | Transient notices (`sonner` or shadcn toast) |
| Badge / Chip | Status: `queued/running/completed/failed/waiting_memory/degraded` |
| Progress | Determinate + indeterminate variants |
| Card, Panel, Section | Surface containers |
| DataTable | Projects, jobs, artifacts |
| ScrollArea, VirtualList | Clip gallery |
| Tooltip | Icon-only actions, with keyboard access |
| Skeleton | Loading states |

**Custom components:** `StageTimeline`, `ProgressBar` (step-aware), `ClipCard`, `PreviewPlayer`, `CaptionList`, `CropOverlay`, `TimelineStrip`, `MemoryIndicator`, `DiagnosticsTable`.

## 6. Status badge language

| State | Badge | Color |
| --- | --- | --- |
| `queued` | Queued | neutral |
| `preflight` | Checking… | neutral |
| `running` | Processing | accent |
| `checkpointing` | Saving… | accent |
| `waiting_memory` | Waiting for memory | warning |
| `completed` | Done | success |
| `failed` | Failed | destructive |
| `cancelled` | Cancelled | neutral |
| degraded | `Degraded` / `Fallback` | warning |

## 7. Interaction patterns

- **Optimistic UI:** allowed only for reversible actions (caption text edit). Never for renders or deletes.
- **Unsaved changes:** editor shows a dirty indicator; navigation prompts before discarding.
- **Rollback:** EDL version history is browsable with a diff summary and a confirm-to-rollback action.
- **Keyboard:** `Space` play/pause, `←/→` frame step, `Shift+←/→` 1 s, `C` caption edit, `R` re-render, `Esc` cancel/deselect. Full list in [EDITOR_WORKSPACE](EDITOR_WORKSPACE.md).
- **Motion:** 120–200 ms, ease-out; disabled under `prefers-reduced-motion`.

## 8. Icons and imagery

- One icon family (Lucide via shadcn), 16/20/24 px, stroke 1.5–2.
- No emoji as UI iconography in shipped chrome.
- Empty states use simple illustrative SVGs with accent tint — not stock photos.

## 9. Accessibility rules

- Focus visible on every interactive element.
- Contrast ≥ 4.5:1 body, ≥ 3:1 large text and UI borders.
- Live regions announce stage changes and completion.
- All controls reachable and operable by keyboard.
- Touch targets ≥ 40 px (for trackpad/touchscreen laptops).

## 10. Implementation notes

- Tokens as CSS variables: `--background`, `--primary`, `--radius`, etc. (shadcn convention).
- Dark theme only in MVP; theme tokens structured so a light theme can be added without refactoring.
- Storybook-style preview page (`FUTURE`) to audit components in isolation.

## 11. Acceptance criteria

- [ ] Every color/spacing/type value comes from a token — no one-off hex in components.
- [ ] Contrast verified for all text/background pairs.
- [ ] All listed components exist with default, hover, focus, disabled, and loading states.
- [ ] Status badges use the shared language in §6 everywhere.
- [ ] Keyboard interactions documented and tested.
