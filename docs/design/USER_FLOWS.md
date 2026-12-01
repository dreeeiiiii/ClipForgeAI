# User Flows

`STATUS: APPROVED`

**Authority for:** end-to-end flows, state transitions, and decision points from the user's perspective.
Related: [UI_UX.md](UI_UX.md) · [PROCESSING_PIPELINE.md](../technical/PROCESSING_PIPELINE.md) · [JOB_QUEUE.md](../technical/JOB_QUEUE.md)

---

## 1. Primary flow — source to export

```mermaid
flowchart TD
    START["Open app"] --> DASH["Dashboard"]
    DASH --> NEW["New Project"]
    NEW --> SRC{"Source type?"}
    SRC -->|YouTube URL| AUTH["Authorization notice<br/>paste authorized URL"]
    SRC -->|Upload| PICK["Select file<br/>size/type checked"]
    AUTH --> CFG["Configure settings<br/>duration · count · language · model · profile"]
    PICK --> CFG
    CFG --> STARTJOB["Start processing"]
    STARTJOB --> MEM{"Memory preflight"}
    MEM -->|insufficient| WAIT["waiting_memory<br/>explanation + Retry"]
    WAIT --> MEM
    MEM -->|ok| PROC["Processing view<br/>16 stages, live progress"]
    PROC -->|failure| ERR["Error card<br/>code · detail · hint · Retry"]
    ERR --> PROC
    PROC -->|cancel| CANCELLED["Cancelled<br/>resumes from checkpoint"]
    CANCELLED --> PROC
    PROC -->|success| CLIPS["Generated Clips gallery"]
    CLIPS --> EDIT["Video Editor"]
    EDIT --> EXPORT["Export"]
    EXPORT --> DONE["Downloadable MP4"]
```

## 2. New Project flow

1. Choose source type.
2. **YouTube:** paste URL → authorization notice displayed → validate (SSRF/host rules) → import.
3. **Upload:** pick file → streamed upload with size/type checks → metadata via `ffprobe`.
4. Configure settings:
   - Target duration (default **60 s**, configurable bounds)
   - Number of clips
   - Language (`auto` / English / Filipino)
   - AI model (default low-resource profile)
   - Export profile (default 1080×1920; 720×1280 available)
   - Effects toggles
5. **Start** → job created (`202`) → navigate to Processing.

Settings are persisted as project defaults so re-runs don't require re-entry.

**P2-09 boundary (2026-12-01):** steps 1–3 and the Start action are implemented — both source paths submit through the New Project page with inline validation, authorization notice and acknowledgement. Step 4 settings are collected and validated in the UI but **not persisted** (no settings-write API exists; session display only) and Start does not yet create a processing job — acquisition confirmation replaces it until the pipeline orchestrator lands. See Q-25.

## 3. Processing flow

```mermaid
flowchart LR
    Q[queued] --> P[preflight]
    P -->|ok| R[running]
    P -->|no memory| W[waiting_memory]
    W -->|backoff + memory free| P
    R --> C[checkpointing]
    C -->|next stage| P
    C -->|done| DONE[completed]
    R -->|error| F[failed]
    F -->|retry| P
    R -->|cancel| X[cancelled]
    X -->|re-run| P
```

**UI shows:** stage list (16) with per-stage state, current percentage with step counts, elapsed time, live log tail (collapsible), memory/disk indicators, and **Cancel**.

- Refreshing the browser restores exact state (SSE reconnect + DB replay).
- Failures show code, detail, and hint with a **Retry from last checkpoint** action.
- `waiting_memory` shows available vs. required and what to close.

## 4. Clips gallery flow

Each clip card shows: 480p preview thumbnail, duration, **score with an "editorial estimate" label**, hook text, title, badges for `degraded`/`fallback`, and actions:

`Preview` · `Edit` · `Export` · `Copy metadata` · `Delete`

Filtering/sorting: by score, duration, status. Bulk selection for export is `FUTURE`.

## 5. Editing flow

Detailed in [EDITOR_WORKSPACE.md](EDITOR_WORKSPACE.md). Summary:

```
Preview → identify issue → make non-destructive edit (new EDL version)
  → dirty indicator → Preview re-render (480p) → verify → Export final
```

Every edit creates an EDL version; version history allows rollback. Nothing touches the source file.

## 6. Export flow

1. Choose profile: `vertical_1080` (default) or `vertical_720`.
2. Preflight: memory, disk floor, `libass`, encoder.
3. Render job → progress → validation (resolution, duration, audio, decodability).
4. Success → download + export history entry.
5. Failure → specific reason, log path, retry option; the existing render is retained for diagnosis.

## 7. Settings flow

Sections: **AI models** (list installed models, select default, show sizes, download guidance — never automatic) · **Processing** (threads, thresholds, profile) · **Storage** (paths, retention, cleanup preview) · **Language** · **Captions** (defaults) · **Diagnostics** (link).

Changes take effect for **new** jobs; a notice explains that running jobs are unaffected.

## 8. Diagnostics flow

Open → hardware snapshot (CPU, cores, RAM total/available, GPU with **dedicated vs shared**, disk, FFmpeg capabilities, encoders with available/unverified/absent, Ollama status, installed models) → recommended profile → warnings (e.g. an 18 GB model that cannot fit in RAM) → "Copy report" for troubleshooting.

## 9. Recovery flows

| Situation | User experience |
| --- | --- |
| App restarted mid-job | Dashboard shows job "Processing — resumed at stage 8"; no action needed |
| Browser closed | Reopen → state restored from DB |
| Job failed | Error card with hint → Retry resumes from checkpoint |
| Memory freed after `waiting_memory` | Automatic retry, or manual **Retry** |
| Cancelled | Re-run resumes from last checkpoint |
| Source file moved | Prompt to re-link or re-import |
| Corrupt derived artifact | Regenerated silently with a notice |

## 10. Decision points and exit criteria

| Decision | Criteria | Outcome |
| --- | --- | --- |
| Accept a clip | Coherent, captions correct, framing acceptable | Export |
| Adjust framing | Face off-center / fallback used | Manual crop → re-render |
| Fix caption | Mis-transcription | Edit text → re-render |
| Reject a clip | Weak hook / incomplete | Delete or re-run selection with new settings |
| Change model | Benchmark results warrant it | Settings → new jobs use it |

## 11. Acceptance criteria

- [ ] A first-time user can complete the primary flow without documentation.
- [ ] Every wait state has an explanation and a recoverable action.
- [ ] Refreshing during processing loses no state.
- [ ] Failures always expose code + detail + hint + retry.
- [ ] Scores are visibly labeled as editorial estimates everywhere they appear.
