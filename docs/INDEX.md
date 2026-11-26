# ClipForge AI — Documentation Index

> **Status of this index:** Phase 1 foundation complete and verified. Later-phase features below remain specifications; see PROJECT_STATUS.md for what runs.
> Pages describe approved specifications and plans; implemented portions are identified in the owning document and live status.

This is the central navigation page for all ClipForge AI documentation. Each subject has exactly **one authoritative document**; other pages link to it instead of restating it.

## Conventions

**Status tags** used throughout the documentation:

| Tag | Meaning |
| --- | --- |
| `APPROVED` | Requirement or decision accepted by the project owner. Binding. |
| `PROPOSED` | Technical direction selected but not yet validated by implementation or benchmarks. |
| `ASSUMPTION` | Working belief that has not been verified. May be wrong. |
| `OPEN QUESTION` | Unresolved. Tracked in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md). |
| `FUTURE` | Explicitly out of MVP scope. Do not implement without approval. |
| `ESTIMATE` | A number that has **not** been measured. Never present as fact. |

**Link rule:** relative links only, resolvable from the file that contains them.

---

## 1. Root documentation

| Document | Purpose |
| --- | --- |
| [README.md](../README.md) | Project entry point, quick orientation, doc map |
| [AGENTS.md](../AGENTS.md) | Standing instructions for every AI coding session |
| [CHANGELOG.md](../CHANGELOG.md) | Chronological record of project-level changes |

## 2. Project documentation — `docs/`

| Document | Purpose |
| --- | --- |
| [PROJECT_VISION.md](PROJECT_VISION.md) | Why the project exists; the future it aims for |
| [PROJECT_GOALS.md](PROJECT_GOALS.md) | Measurable goals and the principles behind them |
| [PRD.md](PRD.md) | Product requirements: users, workflows, features, quality bar |
| [MVP_SCOPE.md](MVP_SCOPE.md) | Exact in-scope / out-of-scope boundary for v1 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System structure, processes, module boundaries, diagrams |
| [TECH_STACK.md](TECH_STACK.md) | Approved stack, versions, compatibility notes, alternatives |
| [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md) | Directory layout, file ownership, naming conventions |
| [ROADMAP.md](ROADMAP.md) | Phase 0–9 plan plus future phases |
| [TASKS.md](TASKS.md) | Task backlog with IDs, dependencies, acceptance criteria |
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | Live status: current phase, progress, blockers |
| [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | Unresolved technical and product questions |

## 3. Technical documentation — `docs/technical/`

| Document | Owns this subject |
| --- | --- |
| [technical/PROCESSING_PIPELINE.md](technical/PROCESSING_PIPELINE.md) | The 16-step pipeline, stage contracts, artifacts, caching |
| [technical/AI_ENGINE.md](technical/AI_ENGINE.md) | Ollama integration, prompts, model lifecycle, structured output |
| [technical/RESOURCE_MANAGEMENT.md](technical/RESOURCE_MANAGEMENT.md) | Dynamic memory management, profiles, safeguards, preflight |
| [technical/EDL_SPECIFICATION.md](technical/EDL_SPECIFICATION.md) | Edit Decision List schema and validation rules |
| [technical/EDITING_ENGINE.md](technical/EDITING_ENGINE.md) | Deterministic edit compilation, cut/zoom/silence rules |
| [technical/CAPTION_ENGINE.md](technical/CAPTION_ENGINE.md) | ASS subtitle generation, animation, styling, sync |
| [technical/VISION_ENGINE.md](technical/VISION_ENGINE.md) | Face detection, sampling, framing, center-crop fallback |
| [technical/RENDERING_ENGINE.md](technical/RENDERING_ENGINE.md) | FFmpeg filter graphs, proxies, encoders, export |
| [technical/JOB_QUEUE.md](technical/JOB_QUEUE.md) | Persistent job lifecycle, state machine, recovery |
| [technical/DATABASE.md](technical/DATABASE.md) | Schema, WAL mode, repository layer, migrations |
| [technical/API.md](technical/API.md) | HTTP endpoints, SSE events, error contract |
| [technical/STORAGE.md](technical/STORAGE.md) | On-disk layout, artifacts, retention, cleanup |
| [technical/SECURITY.md](technical/SECURITY.md) | Threat model and required protections |
| [technical/ERROR_HANDLING.md](technical/ERROR_HANDLING.md) | Error taxonomy, user-facing messages, recovery |

## 4. Design documentation — `docs/design/`

| Document | Purpose |
| --- | --- |
| [design/UI_UX.md](design/UI_UX.md) | Interface principles, page inventory, layout rules |
| [design/DESIGN_SYSTEM.md](design/DESIGN_SYSTEM.md) | Tokens, palette, typography, components |
| [design/USER_FLOWS.md](design/USER_FLOWS.md) | End-to-end flows and state transitions |
| [design/EDITOR_WORKSPACE.md](design/EDITOR_WORKSPACE.md) | The editing workspace and its controls |

## 5. Development documentation — `docs/development/`

| Document | Purpose |
| --- | --- |
| [development/SETUP.md](development/SETUP.md) | Windows-first installation and startup |
| [development/CODING_STANDARDS.md](development/CODING_STANDARDS.md) | Python and TypeScript conventions |
| [development/TESTING_STRATEGY.md](development/TESTING_STRATEGY.md) | Test tiers, fixtures, performance tests |
| [development/DEFINITION_OF_DONE.md](development/DEFINITION_OF_DONE.md) | What "done" means for a task |
| [development/DEVELOPMENT_WORKFLOW.md](development/DEVELOPMENT_WORKFLOW.md) | Branching, commits, review, ADR process |
| [development/TROUBLESHOOTING.md](development/TROUBLESHOOTING.md) | Known failure modes and fixes |

## 6. Architecture decision records — `docs/decisions/`

| ADR | Decision | Status |
| --- | --- | --- |
| [decisions/000-template.md](decisions/000-template.md) | ADR format template | — |
| [decisions/001-modular-monolith.md](decisions/001-modular-monolith.md) | Modular monolith | `APPROVED` |
| [decisions/002-local-first.md](decisions/002-local-first.md) | Local-first, no paid APIs | `APPROVED` |
| [decisions/003-sqlite-database.md](decisions/003-sqlite-database.md) | SQLite with WAL | `APPROVED` |
| [decisions/004-persistent-job-queue.md](decisions/004-persistent-job-queue.md) | SQLite-backed job queue | `APPROVED` |
| [decisions/005-ollama-provider.md](decisions/005-ollama-provider.md) | Ollama as AI provider | `APPROVED` |
| [decisions/006-edit-decision-list.md](decisions/006-edit-decision-list.md) | Versioned EDL | `APPROVED` |
| [decisions/007-non-destructive-editing.md](decisions/007-non-destructive-editing.md) | Non-destructive editing | `APPROVED` |
| [decisions/008-ffmpeg-rendering.md](decisions/008-ffmpeg-rendering.md) | FFmpeg as renderer | `APPROVED` |
| [decisions/009-single-worker-concurrency.md](decisions/009-single-worker-concurrency.md) | Single worker, one heavy stage | `APPROVED` |
| [decisions/010-low-resource-sequential-processing.md](decisions/010-low-resource-sequential-processing.md) | Low-resource sequential processing | `APPROVED` |

---

## Reading order

**New to the project:** [README.md](../README.md) → [PROJECT_VISION.md](PROJECT_VISION.md) → [PRD.md](PRD.md) → [MVP_SCOPE.md](MVP_SCOPE.md) → [ROADMAP.md](ROADMAP.md)

**Starting implementation:** [AGENTS.md](../AGENTS.md) → [PROJECT_STATUS.md](PROJECT_STATUS.md) → [TASKS.md](TASKS.md) → [ARCHITECTURE.md](ARCHITECTURE.md) → the relevant technical spec

**Understanding a design choice:** the numbered ADR in `docs/decisions/`, then the linked technical spec for full detail

**Working on the editor UI:** [design/UI_UX.md](design/UI_UX.md) → [design/DESIGN_SYSTEM.md](design/DESIGN_SYSTEM.md) → [design/EDITOR_WORKSPACE.md](design/EDITOR_WORKSPACE.md)
