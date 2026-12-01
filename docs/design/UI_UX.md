# UI/UX

`STATUS: APPROVED (direction and page inventory)`

**Authority for:** interface principles, page inventory, layout rules, and responsive behavior.
Related: [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) · [USER_FLOWS.md](USER_FLOWS.md) · [EDITOR_WORKSPACE.md](EDITOR_WORKSPACE.md)

---

P1-09 implements the foundation dashboard, diagnostics report and live status bar. The resource bar stays fixed at the viewport bottom on long pages. Resource snapshots poll every 5 seconds while visible; diagnostics refresh on request. Settings and media workflows remain planned. P2-09 implements the New Project page (page inventory #2) at `/projects/new`: both source paths (acknowledged YouTube URL and local upload) with the authorization notice beside the submission controls and inline field validation; clip settings are collected session-only because no settings-write API exists yet (Q-25). Processing, gallery, editor, export and settings pages remain planned.

## 1. Direction

A **professional, modern, desktop-first video editing experience** — dark-mode, purple accent, clean typography, video-focused workspaces, real-time progress.

Inspiration: CapCut, OpusClip, and modern creative software — **without copying proprietary interfaces.** We borrow conventions users already know (panel layouts, galleries, timeline strips), not protected visual identity.

## 2. Principles

| Principle | In practice |
| --- | --- |
| **Desktop-first** | Optimized for 1440×900+; usable down to 1024×768; no mobile editing requirement |
| **Dark by default** | Dark surfaces reduce eye strain while reviewing video; light theme is `FUTURE` |
| **Progress is always visible** | Long jobs show stage, percentage, elapsed, and what happens next |
| **Honesty over hype** | Scores labeled as editorial estimates; fallbacks explicitly noted; no "virality guaranteed" language |
| **Recoverable** | Nothing destructive without confirmation; undo/rollback where feasible |
| **Video is the hero** | Preview panes dominate; chrome stays out of the way |
| **Accessible** | Keyboard navigable, ≥4.5:1 contrast for text, focus states, ARIA on custom widgets, reduced-motion respect |
| **Explain the machine** | On limited hardware, communicate *why* something is slow or waiting (e.g. memory reserve) |

## 3. Page inventory

| # | Page | Route | Purpose | Owner doc |
| --- | --- | --- | --- | --- |
| 1 | **Dashboard** | `/` | Projects, recent jobs, quick actions, system health chip | — |
| 2 | **New Project** | `/projects/new` | Source input (URL/upload) + clip settings + start | [USER_FLOWS](USER_FLOWS.md) |
| 3 | **Processing** | `/jobs/:id` | Stage timeline, live progress, cancel/retry, live logs | [USER_FLOWS](USER_FLOWS.md) |
| 4 | **Generated Clips** | `/projects/:id/clips` | Gallery, scores (labeled estimates), metadata, actions | — |
| 5 | **Video Editor** | `/clips/:id/edit` | Preview + trim, captions, crop, effects, metadata | [EDITOR_WORKSPACE](EDITOR_WORKSPACE.md) |
| 6 | **Export** | `/clips/:id/export` | Profile choice, render job, download | — |
| 7 | **Settings** | `/settings` | AI models, threads, thresholds, profiles, storage | — |
| 8 | **System Diagnostics** | `/settings/diagnostics` | Hardware report, capabilities, recommendations | [RESOURCE_MANAGEMENT](../technical/RESOURCE_MANAGEMENT.md) |

## 4. Layout system

```
┌──────────────────────────────────────────────────────────┐
│ Top bar: project name · job status chip · diagnostics   │
├────────────┬─────────────────────────────────────────────┤
│            │                                             │
│  Side nav  │   Content area (workspace)                  │
│  (compact) │   – Dashboard / Gallery / Processing        │
│            │   – Editor: player + panels                 │
│            │                                             │
├────────────┴─────────────────────────────────────────────┤
│ Status bar: memory · disk · queue · model state         │
└──────────────────────────────────────────────────────────┘
```

- **Side nav** collapses to icons under ~1200 px.
- **Status bar** is the always-available answer to "is my machine okay?" — available RAM, free disk, queued jobs, resident model.
- **Modals** only for destructive/confirming actions (delete project, purge artifacts, discard caption edits).
- **Toasts** for transient notices; persistent warnings also live in the page so they don't vanish.

## 5. Progress and waiting UX (critical on this hardware)

Stages show: name, progress bar with **step counts** (e.g. "Chunk 12 of 34"), elapsed time, and a plain-language description.

States that need dedicated treatment:

| State | UI treatment |
| --- | --- |
| `waiting_memory` | Amber panel: available vs. required, what to close, **Retry** button |
| `ai_degraded` | Warning badge on the clip: "AI scoring unavailable — rule-based selection used" |
| `center_crop_fallback` | Notice on the clip: framing fallback in use, manual crop available |
| Long render | Elapsed time + `ESTIMATE` ETA only if a real benchmark exists; otherwise honest "still rendering" |
| Model loading | "Loading Qwen3 1.7B…" with a spinner and cancel option |

**Never show a fake or interpolated percentage.** If a stage can't report progress, show an indeterminate bar with elapsed time.

## 6. Responsiveness and performance

- Frontend must stay responsive while jobs run — progress comes over SSE, never blocking renders.
- Virtualize long clip galleries and long caption lists.
- Lazy-load the editor route; heavy preview players load on demand.
- Preview uses the 480p proxy for scrubbing; switch to full-res only for final checks.

## 7. Accessibility

- Full keyboard operability for the editor (shortcuts documented in [EDITOR_WORKSPACE](EDITOR_WORKSPACE.md)).
- Visible focus rings; ARIA roles for sliders, tabs, galleries, and live regions for progress.
- Contrast ≥ 4.5:1 for body text; captions preview must show real legibility.
- `prefers-reduced-motion` disables non-essential animation.
- Never rely on color alone to convey status (add icons/text).

## 8. Empty, loading, and error states

Every page defines three states:

- **Empty:** explains what to do next with a primary action (e.g. "Import a video to get started").
- **Loading:** skeleton or progress, never a blank screen.
- **Error:** code + message + hint + action, per [ERROR_HANDLING](../technical/ERROR_HANDLING.md).

## 9. Copy voice

Direct, calm, technical-but-plain. Avoid hype and certainty claims.

- ✅ "Highlight selected — score is an editorial estimate, not a prediction."
- ❌ "🔥 This clip will go viral!"
- ✅ "Not enough free memory to start transcription. Close other applications, then retry."
- ❌ "Something went wrong."

## 10. Acceptance criteria

- [ ] All eight pages exist with empty/loading/error states defined.
- [ ] Dark theme is the default and meets contrast requirements.
- [ ] Progress, memory, disk, and model state are visible during processing.
- [ ] Fallback and degraded states are clearly labeled, not hidden.
- [ ] Editor is fully keyboard operable.
- [ ] No UI copy claims unmeasured performance or guaranteed outcomes.

## 11. Future improvements

Light theme · custom accent colors · transcript search across projects · dark/light preview backgrounds · dockable editor panels.
