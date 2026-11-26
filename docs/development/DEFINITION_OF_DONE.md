# Definition of Done

`STATUS: APPROVED`

A task is done only when **all** applicable checks pass. Partial work is `IN PROGRESS`, not done.

---

## 1. Code

- [ ] Implements the task's acceptance criteria — no unrelated changes.
- [ ] Follows [CODING_STANDARDS.md](CODING_STANDARDS.md).
- [ ] Respects approved ADRs; if it changes an architectural decision, an ADR is added/updated first.
- [ ] No new dependency added without stated justification and approval.
- [ ] No dead code, no commented-out blocks, no speculative abstraction.

## 2. Verification (must be actually run)

- [ ] `ruff check .` and `ruff format .` pass.
- [ ] `mypy` passes (where configured).
- [ ] `pytest` passes — including any new tests written for the change.
- [ ] `npm run lint` and `npm run typecheck` pass.
- [ ] `npm test` passes.
- [ ] Relevant E2E spec passes if a user-facing flow changed.
- [ ] **Results reported honestly** — never claim a pass without running it.

## 3. Tests

- [ ] New behavior has tests at the right tier ([TESTING_STRATEGY](TESTING_STRATEGY.md)).
- [ ] Failure/cleanup paths tested where applicable (cancel, invalid input, missing artifact).
- [ ] Security-relevant changes include hostile-input tests.
- [ ] No test introduced that requires a GPU, network AI, or large media.

## 4. Documentation

- [ ] The **owning** document updated (one authority per subject — see [INDEX](../INDEX.md)).
- [ ] No doc claims an unimplemented feature works; statuses corrected (`PROPOSED`/`FUTURE`).
- [ ] Performance figures remain marked `ESTIMATE` unless a real measurement was recorded.
- [ ] New architectural decision → new ADR; changed decision → updated ADR + cross-links.
- [ ] `CHANGELOG.md` updated for user-visible changes.

## 5. Status tracking

- [ ] Task marked complete in [TASKS.md](../TASKS.md) with the real verification result.
- [ ] [PROJECT_STATUS.md](../PROJECT_STATUS.md) updated if phase/milestone/blockers changed.
- [ ] New questions or risks logged in [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md).

## 6. Security & safety

- [ ] No `shell=True` / `os.system`; list-form argv only.
- [ ] All external inputs validated; all paths workspace-confined.
- [ ] No source media written to or deleted.
- [ ] No secrets committed; `.env` git-ignored.
- [ ] Service remains loopback-bound by default.
- [ ] Model/transcript text never reaches a command or filter string unvalidated.

## 7. Resource responsibility

- [ ] Heavy work goes through the single-slot scheduler + memory preflight.
- [ ] Streams file I/O; no whole-media loads.
- [ ] Thread caps read from configuration, not hard-coded.
- [ ] Temp files cleaned on completion, cancel, and failure.

## 8. UX honesty

- [ ] Loading/empty/error states defined for touched UI.
- [ ] Degraded/fallback conditions are visible to the user.
- [ ] Scores and estimates labeled accurately.
- [ ] Keyboard and contrast requirements respected for touched components.

## 9. Scope

- [ ] No out-of-scope feature added ([MVP_SCOPE](../MVP_SCOPE.md) §2).
- [ ] No Docker/Redis/K8s/microservices/agent frameworks introduced.
- [ ] Original request fully addressed; blockers reported instead of silently worked around.

## 10. Release gate for the MVP overall

All twelve (+hardware) acceptance criteria in [MVP_SCOPE §5](../MVP_SCOPE.md) verified end-to-end on the target machine, with the verification evidence recorded.
