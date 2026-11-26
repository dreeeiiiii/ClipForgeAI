# Development Workflow

`STATUS: APPROVED`

How work moves from request to done, and how decisions get recorded.

---

## 1. Session protocol (for human and AI contributors)

1. Read [AGENTS.md](../../AGENTS.md).
2. Read the relevant docs (`INDEX.md` → owning document).
3. Check [PROJECT_STATUS.md](../PROJECT_STATUS.md) and [TASKS.md](../TASKS.md).
4. **Understand existing implementation before modifying files.**
5. Produce a concise implementation plan.
6. Implement **one focused task at a time**.
7. Run lint, type check, and tests.
8. Verify actual functionality (not just that it compiles).
9. Update the owning doc + task status.
10. Report blockers and unresolved issues honestly.

## 2. Phases

Work is gated by phase; see [ROADMAP.md](../ROADMAP.md).

| Phase | Gate to enter |
| --- | --- |
| 0 Planning & documentation | Owner approval (done) |
| 1 Foundation | **Explicit owner approval** |
| 2+ | Prior phase accepted; Phase 2 explicitly requires owner approval after the Phase 1 stop |

Never start a phase before the previous one is accepted. Never implement out-of-scope features without approval.

## 3. Task lifecycle

```
pending → in_progress → verification → done
                ↓
            blocked (with reason logged)
```

- One task `in_progress` at a time.
- `done` only after [DEFINITION_OF_DONE](DEFINITION_OF_DONE.md) is satisfied.
- Task status lives in [TASKS.md](../TASKS.md); the change and its real results are recorded there.

## 4. Branching and commits

Repository initialized in Phase 1; owner-authorized verified local checkpoints are on main. Future task branches follow the naming convention below.

| Topic | Convention |
| --- | --- |
| Base branch | `main` |
| Branch names | `feat/<task-id>-short`, `fix/<task-id>-short`, `docs/<topic>` |
| Commits | Imperative subject, focused, one concern: "Add transcript normalization stage" |
| Scope | Never bundle dependency bumps with feature work |
| Data | Never commit `data/`, `.env`, `venv/`, `node_modules/`, model files |

**Committing requires explicit owner instruction** — agents do not commit, push, or amend on their own ([AGENTS.md](../../AGENTS.md)).

## 5. Architecture Decision Records

Required when a change alters an approved architectural decision, introduces a significant new technology, or changes a documented contract.

**Process:**
1. Copy [decisions/000-template.md](../decisions/000-template.md) → `decisions/NNN-short-name.md`.
2. Fill Context → Decision → Consequences → Alternatives → Compliance → Related.
3. Set status `PROPOSED`; the owner approves → `APPROVED`.
4. Update the affected spec + [INDEX.md](../INDEX.md) + [CHANGELOG.md](../../CHANGELOG.md) in the same change.
5. Never leave an ADR contradicting a spec — both must be updated together.

Next ADR number: **011** (000–010 used).

## 6. Documentation workflow

- **One authoritative document per subject**; others link rather than duplicate.
- Relative links only; keep [INDEX.md](../INDEX.md) accurate when adding files.
- Behavior changed → owning doc updated in the same change.
- Status tags used consistently (`APPROVED` / `PROPOSED` / `ASSUMPTION` / `OPEN QUESTION` / `FUTURE` / `ESTIMATE`).

## 7. Quality gates

| Gate | Command |
| --- | --- |
| Python lint/format | `ruff check .` / `ruff format .` |
| Python types | `mypy backend/app` |
| Python tests | `pytest` |
| Frontend types | `npm run typecheck` |
| Frontend lint | `npm run lint` |
| Frontend tests | `npm test` |
| E2E | `npm run test:e2e` in frontend (runs the installed Playwright test command) |

All must pass before a task is `done`. If a gate can't be run, say so explicitly — **never fabricate results**.

## 8. Scope control

- Implement only the approved task; avoid unrelated changes.
- If work reveals a missing requirement → log it in [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md) or [TASKS.md](../TASKS.md) and ask, instead of deciding unilaterally.
- Out-of-scope items from [MVP_SCOPE](../MVP_SCOPE.md) §2 are blocked by default.

## 9. Benchmarks

Performance defaults are provisional until measured. When a benchmark task from [RESOURCE_MANAGEMENT §8](../technical/RESOURCE_MANAGEMENT.md) is executed:

1. Use **short authorized samples first** — never a two-hour podcast to start.
2. Record: metric, value, hardware profile, date, tool versions.
3. Update the doc and remove the `ESTIMATE` label only for that measured value.
4. Never present an unmeasured number as a result.

## 10. Reporting

At the end of any significant unit of work, report:
- What was done and verified (with real command results)
- Files changed
- Documentation updated
- Blockers, risks, unresolved questions
- The recommended next task
