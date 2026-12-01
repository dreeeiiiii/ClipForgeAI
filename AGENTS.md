# AGENTS.md — Standing Instructions

**Read this file before any development work.** It applies to every AI coding session in this repository.

Current project state: **Phases 0 and 1 complete; Phase 2 (P2-01 through P2-10) complete and verified; owner explicitly authorized Phase 3 on 2026-12-01.** Complete exactly one dependency-ready task per session, commit locally, then stop for `/resume`. Phase 4 requires explicit owner approval. See docs/PROJECT_STATUS.md for verified functionality and limitations.

---

## Before you write code

1. **Read this file first**, then the relevant doc in [`docs/INDEX.md`](docs/INDEX.md) (one authoritative document per subject — don't guess).
2. Check [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md) and [`docs/TASKS.md`](docs/TASKS.md) for current phase, next task, and blockers.
3. **Understand existing implementation before modifying files.** Read neighbors, imports, and tests first.
4. Follow approved architecture decisions in [`docs/decisions/`](docs/decisions/). If your change alters one, write/update an ADR **before** implementing.
5. Produce a **concise implementation plan** before starting.

## While you work

6. Implement **one focused task at a time**; mark it in_progress → done.
7. **Avoid unrelated changes.** No drive-by refactors, no dependency churn, no scope expansion.
8. **Avoid unnecessary dependencies.** Justify any new package; get approval.
9. Write appropriate tests at the right tier ([`docs/development/TESTING_STRATEGY.md`](docs/development/TESTING_STRATEGY.md)).
10. Run linting and type checking: `ruff check .` · `mypy` · `pytest` · `npm run lint` · `npm run typecheck` · `npm test`.
11. **Verify actual functionality** — not just that it compiles.
12. Update the **owning** documentation when behavior changes; keep links valid.
13. Update task status in [`docs/TASKS.md`](docs/TASKS.md) and status in [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md).
14. Record architectural changes as new ADRs (next number: **011**).
15. Report blockers and unresolved questions in [`docs/OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md).

## Never

16. **Never fabricate test results.** Only claim a pass if you ran it and saw it pass.
17. **Never execute arbitrary AI-generated commands.** Only commands you have reasoned about and verified are appropriate.
18. **Never modify original source media.** Reads only; all edits go through the EDL.
19. **Never implement out-of-scope features** without explicit approval ([`docs/MVP_SCOPE.md`](docs/MVP_SCOPE.md) §2).
20. **Never commit, push, amend, or create PRs** unless the owner explicitly asks.

## Project facts you must not contradict

- **Hardware:** AMD Ryzen 5 5500U, **~7.3 GB usable RAM**, AMD **integrated** GPU, **no CUDA / no dedicated VRAM**, Windows. There is no 32 GB RAM and no discrete GPU.
- **Runtime:** FastAPI serves the built frontend; Vite runs only during frontend development.
- **Concurrency:** **one heavy processing stage at a time**, dynamic memory gating with a configurable system safety reserve (~1.5 GB `ESTIMATE`). Fixed large memory budgets are rejected ([ADR-010](docs/decisions/010-low-resource-sequential-processing.md)).
- **Models:** Qwen3 1.7B quantized proposed default; 4B optional; **8B and `qwen3-coder` are never defaults** and are never deleted without owner permission. Models are never auto-downloaded.
- **Editing:** non-destructive; versioned EDL is the single source of truth; AI proposes, Python/FFmpeg execute; an LLM never generates shell commands.
- **Performance numbers are `ESTIMATE` until benchmarked.** Never present an unmeasured figure as a result.
- **Excluded for the MVP:** Docker, Redis, Kubernetes, microservices, agent frameworks, cloud deployment, payments, social publishing/scheduling/analytics.

## Quality gates (must pass before a task is `done`)

| Backend                          | Frontend            |
| -------------------------------- | ------------------- |
| `ruff check .` · `ruff format .` | `npm run lint`      |
| `mypy backend/app`               | `npm run typecheck` |
| `pytest`                         | `npm test`          |

Full definition of done: [`docs/development/DEFINITION_OF_DONE.md`](docs/development/DEFINITION_OF_DONE.md).

## Where to find detail

| Topic                   | Document                                                                         |
| ----------------------- | -------------------------------------------------------------------------------- |
| Index of all docs       | [`docs/INDEX.md`](docs/INDEX.md)                                                 |
| Scope / what's excluded | [`docs/MVP_SCOPE.md`](docs/MVP_SCOPE.md)                                         |
| Architecture & modules  | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)                                   |
| Pipeline stages         | [`docs/technical/PROCESSING_PIPELINE.md`](docs/technical/PROCESSING_PIPELINE.md) |
| Memory & hardware       | [`docs/technical/RESOURCE_MANAGEMENT.md`](docs/technical/RESOURCE_MANAGEMENT.md) |
| EDL contract            | [`docs/technical/EDL_SPECIFICATION.md`](docs/technical/EDL_SPECIFICATION.md)     |
| AI / Ollama             | [`docs/technical/AI_ENGINE.md`](docs/technical/AI_ENGINE.md)                     |
| Security rules          | [`docs/technical/SECURITY.md`](docs/technical/SECURITY.md)                       |
| Coding standards        | [`docs/development/CODING_STANDARDS.md`](docs/development/CODING_STANDARDS.md)   |
| Setup (Windows)         | [`docs/development/SETUP.md`](docs/development/SETUP.md)                         |
| Roadmap & phases        | [`docs/ROADMAP.md`](docs/ROADMAP.md)                                             |
