# ADR-006: Versioned Edit Decision List (EDL)

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §8, §10 |

## Context

The editor UI and the renderer must agree on exactly what a clip is: which source segments, which cuts, which crop, which zooms, which caption text and timings, which audio adjustments, and what output resolution.

Two failure modes must be prevented:
1. The renderer hard-codes editing logic, so the UI cannot change it.
2. Each manual tweak re-runs an expensive pipeline stage (re-transcription would take minutes on this CPU).

## Decision

Every clip has a **versioned, validated EDL document** that is the **single source of truth** for all editing intent. The frontend editor and the rendering engine consume the *same* validated contract.

- The **foundational EDL schema is defined and frozen before the rendering engine is implemented** (ordering constraint from the project brief).
- Every mutation creates a new immutable **version** (`edl_v1`, `edl_v2`, …) with a `parent_version` link; the active version pointer moves forward. History is never rewritten.
- Validation runs on every write through Pydantic schemas: no negative durations, no source ranges outside the media, no overlapping segments, no caption outside the clip window, all references resolve to real transcript segment/word IDs.
- The LLM references **transcript segment and word IDs**, never raw invented timestamps; derived times are computed from the validated transcript during EDL compilation.
- Both preview and export renders read the identical EDL version.

## Consequences

### Positive
- Non-destructive by construction; source media is never touched.
- Manual edits are cheap: change the EDL, re-render that clip only.
- Rendering becomes a pure function of `(source, EDL, profile)`, which is highly testable.
- Rollback is a pointer move; diffing two versions explains exactly what a user changed.

### Negative
- Schema evolution requires migration/versioning discipline.
- Adding a new effect means updating the schema, the editor UI, and the renderer — three touchpoints instead of one.
- Validation failures block renders; error messages must be genuinely actionable.

### Risks
- **Schema churn during Phase 6.** Mitigation: schema-first freeze in Phase 5, additive-only changes afterward, explicit `edl_version` field, and a contract test suite.
- **Split-brain between UI and renderer.** Mitigation: shared Pydantic schemas as the origin of truth, with generated TypeScript types derived from them rather than hand-maintained.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| FFmpeg command stored as the edit record | Opaque, unvalidatable, unsafe (command-shaped data near a subprocess), impossible to diff meaningfully |
| JSON blob edited freely by the frontend | No validation boundary; UI bugs silently produce broken renders |
| Deterministic re-render from UI state only | Loses history and durability; a crash loses the user's edits |
| Full NLE-style XML (EDL/FCPXML/xlt) | Far more complexity than MVP needs; no interoperability requirement yet |

## Compliance

- No render may start without successful EDL validation.
- No module writes to a source media file ([ADR-007](007-non-destructive-editing.md)).
- Frontend never constructs a render command; it only writes EDL versions.
- A contract test validates every schema migration and every sample EDL fixture.

## Related

[ADR-007](007-non-destructive-editing.md) · [ADR-008](008-ffmpeg-rendering.md) · [technical/EDL_SPECIFICATION.md](../technical/EDL_SPECIFICATION.md) · [technical/EDITING_ENGINE.md](../technical/EDITING_ENGINE.md)
