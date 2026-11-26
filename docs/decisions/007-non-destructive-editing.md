# ADR-007: Non-Destructive Editing

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §8, §11 |

## Context

Users re-run and re-tweak clips repeatedly. If any step overwrote or re-encoded the original source, mistakes would be unrecoverable, re-imports would be required, and quality would degrade with each pass. Imported YouTube videos and personal recordings may be the only copy.

## Decision

**Original source media is never modified** — not re-encoded, not trimmed in place, not renamed, not moved without the user's action, never written to by any pipeline stage.

- All edits are expressed as a versioned [EDL](../technical/EDL_SPECIFICATION.md); renders read the source and write to a new output path.
- Intermediate artifacts (audio, proxies, tracked frames) are derived files in `data/projects/<id>/artifacts/` and are safe to delete and regenerate.
- Destructive operations (delete source, delete project) are **explicit user actions**, separate from any processing job, and are confirmed in the UI.
- Automatic cleanup only ever touches `data/tmp/` and expired derived artifacts — never sources.

## Consequences

### Positive
- Mistakes are always recoverable; the source stays pristine.
- Experimentation is free — try a different style, re-render, compare.
- Caching and retries are safe because inputs are immutable.
- Provenance is clear: derived files always reference an immutable source.

### Negative
- Disk usage grows: source + proxies + artifacts + renders coexist. Requires a retention policy ([STORAGE.md](../technical/STORAGE.md)).
- Render is always a fresh read of the source rather than an incremental in-place edit, which costs CPU time.

### Risks
- **Disk exhaustion on a 115 GB free drive** with large source videos. Mitigation: preflight disk checks, configurable retention, cleanup of stage temporaries, and warnings before long renders.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| In-place trimming of source files | Irreversible; violates the core requirement |
| Destructive intermediate re-encoding | Generational quality loss and unrecoverable mistakes |
| Editing directly on the source with instant save | No version history, no undo, high blast radius on a crash |

## Compliance

- No stage may open a source file in a write mode; code review checks for write handles on `data/projects/*/sources/`.
- FFmpeg invocations must always specify an explicit `-y` output path outside the sources directory.
- Cleanup routines are allow-listed to `data/tmp/` and derived-artifact paths.

## Related

[ADR-006](006-edit-decision-list.md) · [technical/STORAGE.md](../technical/STORAGE.md) · [technical/SECURITY.md](../technical/SECURITY.md)
