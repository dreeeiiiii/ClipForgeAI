# Coding Standards

`STATUS: APPROVED`

Conventions for Python (backend/worker) and TypeScript (frontend). Tooling enforces most of this: Ruff + mypy for Python, ESLint + Prettier + `tsc` for TypeScript.

---

## 1. General rules

1. **Read [AGENTS.md](../../AGENTS.md) first.** Follow approved ADRs.
2. Match the surrounding code's style before inventing a new pattern.
3. No comments unless the *why* is non-obvious; never narrate what the code does.
4. No dead code, no commented-out blocks, no speculative abstractions.
5. No new dependencies without a stated need and owner approval.
6. **Never modify source media files.** Never write to `data/projects/*/sources/`.
7. Never build a shell command by string interpolation; use list argv with `shell=False`.
8. Never treat transcript/model text as instructions (see [SECURITY §7](../technical/SECURITY.md)).

## 2. Python

### Structure
- Feature modules under `backend/app/modules/<feature>/`; internals private to the module.
- `domain` is pure (no I/O imports). `adapters` implement `ports`. Routers stay thin.
- Dependency injection at the composition root — no service locator, no global mutable state.

### Style
- `snake_case` for modules/functions/vars, `PascalCase` for classes, `UPPER_SNAKE` for constants.
- Type annotations on all public functions; `mypy` clean (recommended strictness).
- Pydantic models for every external boundary: API request/response, AI output, EDL, settings.
- Prefer small pure functions; push I/O to the edges.
- Raise domain-specific exceptions; map to error codes in one place ([ERROR_HANDLING](../technical/ERROR_HANDLING.md)).

### Example shape
```python
def compile_edl(ctx: CompilationContext, repo: EdlRepository) -> Edl:
    highlights = ctx.highlights
    framing = ctx.vision or FallbackFraming.center_crop(ctx.source)
    edl = build_edl_document(highlights, framing, ctx.captions)
    issues = validate_edl(edl, ctx.transcript, ctx.source)
    if issues.has_errors():
        raise EdlValidationError(issues)
    return repo.create_version(ctx.clip_id, edl, created_by="system")
```

### Errors and logging
- Structured logging with `trace_id`/`job_id`/`stage`; no transcript contents or media dumps at `INFO`.
- Distinguish `Resource` vs `Transient` vs `Integrity` classes; don't raise bare `Exception`.

### Async
- Use `async` only for I/O-bound API work. CPU/native work runs in the worker, not the event loop.

## 3. TypeScript / React

### Structure
- Feature folders: `features/<name>/{components,hooks,api.ts,types.ts,store.ts}`.
- Only `lib/api.ts` performs network calls; TanStack Query for server state, Zustand for UI state.
- No cross-feature component imports — promote shared pieces to `components/shared/`.

### Style
- `strict: true`; no `any` (use `unknown` + narrowing); no non-null assertion abuse.
- Components: `PascalCase`, function components with hooks; co-locate types with usage.
- Derive types from the Pydantic-generated schema (generated types), never hand-duplicate contracts.
- Prefer explicit returns and exhaustive `switch` with `never` checks.

### Example shape
```tsx
export function ClipCard({ clip, onOpen }: ClipCardProps) {
  const scoreLabel = `${Math.round(clip.score * 100)}% · editorial estimate`;
  return (
    <button type="button" onClick={() => onOpen(clip.id)} aria-label={`Open ${clip.title}`}>
      <ClipPreview src={clip.previewUrl} />
      <span className="text-sm text-muted-foreground">{scoreLabel}</span>
    </button>
  );
}
```

### State
- Never duplicate server state into local state.
- Optimistic updates only for reversible edits; roll back on error.

## 4. Shared contracts

- The **EDL schema is the single source of truth** ([ADR-006](../decisions/006-edit-decision-list.md)).
- TypeScript types are **generated from** the Pydantic schemas — no parallel hand-maintained definitions.
- Error codes are registered in one Python module and mirrored for frontend handling.

## 5. Testing expectations

- Every non-trivial module has tests at the appropriate tier ([TESTING_STRATEGY](TESTING_STRATEGY.md)).
- Tests assert real behavior; never assert on mocks alone.
- Fixtures for hostile inputs (SSRF, traversal, injection, invalid AI JSON) exist and are used.

## 6. Security rules (non-negotiable)

- `shell=False` everywhere; grep-clean for `shell=True` / `os.system`.
- Path access only through the workspace resolver.
- Validate and bound every external input.
- Loopback binding; host/origin checks.
- Never log secrets (there should be none) or full media/transcripts.

## 7. Performance rules

- Never read a whole media file into memory.
- One heavy stage at a time — never introduce parallel heavy work without an ADR.
- Stream file I/O; bound buffers; set thread caps from configuration.
- Preflight memory/disk before heavy work.

## 8. Documentation rules

- Behavior changes update the owning doc in the same change.
- Architectural changes require a **new ADR** (see [DEVELOPMENT_WORKFLOW](DEVELOPMENT_WORKFLOW.md)).
- Never document an unimplemented feature as working; use `PROPOSED`/`FUTURE`.
- Keep performance numbers marked `ESTIMATE` until measured.

## 9. Git hygiene

- Small, focused commits; imperative subject ("Add transcript normalization stage").
- No commits of `data/`, `.env`, `node_modules`, `venv`, or model files.
- No dependency bumps bundled with feature work.
- Never commit without explicit owner instruction (per [AGENTS.md](../../AGENTS.md)).

## 10. Enforcement

| Check | Command |
| --- | --- |
| Python lint/format | `ruff check .` / `ruff format .` |
| Python types | `mypy backend/app` |
| Python tests | `pytest` |
| TS types | `npm run typecheck` |
| TS lint/format | `npm run lint` |
| TS tests | `npm test` |
