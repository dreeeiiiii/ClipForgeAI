# Repository Structure

`STATUS: APPROVED target layout; Phase 1 foundation exists; future feature modules remain planned`

P1-02 creates `backend/app/` and unit/contract tests. Root `pyproject.toml` owns pytest/mypy configuration so checks work from the repository root; `.ruff.toml` owns lint/format configuration. Other directories below remain targets. The rest of this tree remains the approved target for later phases.

---

## 1. Top-level layout

```
AIVideoEditor/
├── README.md                     # entry point, doc map
├── AGENTS.md                     # standing instructions for AI coding sessions
├── CHANGELOG.md                  # project-level change log
├── .gitignore                    # ignores data/, venv, node_modules, dist, caches
├── .env.example                  # documented configuration keys (no secrets)
│
├── backend/
│   ├── requirements-dev.txt      # pinned testing/quality tools (tool config at root)
│   ├── requirements.txt          # pinned runtime dependencies
│   ├── app/
│   │   ├── main.py               # FastAPI composition root, static mount
│   │   ├── config.py             # typed settings from environment
│   │   ├── api/                  # delivery layer: routers, DTOs, SSE
│   │   ├── domain/               # pure entities + EDL schema + validation
│   │   ├── application/          # use cases, orchestration, services
│   │   ├── ports/                # abstract interfaces
│   │   ├── adapters/             # ffmpeg, whisper, ollama, sqlalchemy, fs
│   │   └── modules/              # feature modules (see §3)
│   ├── worker/
│   │   ├── runner.py             # worker entrypoint, claim loop
│   │   ├── scheduler.py          # heavy-slot + memory preflight gate
│   │   └── stages/               # one module per pipeline stage
│   ├── migrations/               # Alembic
│   └── tests/                    # pytest suites
│
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── app/                  # router, providers, layout shell
│       ├── features/             # feature-based modules (see §4)
│       ├── components/ui/        # shadcn/ui primitives
│       ├── components/shared/    # cross-feature presentational components
│       ├── lib/                  # api client, utils, types
│       ├── stores/               # zustand slices
│       └── tests/                # vitest + playwright
│
├── docs/                         # 50 files; see INDEX.md for the authoritative map
│   ├── INDEX.md
│   ├── technical/
│   ├── design/
│   ├── development/
│   └── decisions/
│
├── scripts/                      # Windows-first startup + maintenance scripts
│   ├── setup.ps1
│   ├── start.ps1
│   └── doctor.ps1                # hardware/system diagnostics entry
│
└── data/                         # runtime workspace — GITIGNORED
    ├── clipforge.db              # SQLite (WAL: -wal / -shm siblings)
    ├── projects/<project_id>/   # sources, artifacts, renders, logs
    └── tmp/                      # stage scratch; cleaned on startup and after stages
```

**Existing file preserved:** `.vscode/settings.json` (user editor theming) stays at the repository root and is never modified by the project.

Current tooling at the root: `pyproject.toml`, `.ruff.toml`; Windows commands: `scripts/setup.ps1`, `start.ps1`, `doctor.ps1`, `check.ps1`; boundary generator: `scripts/generate_types.py`.

## 2. Ownership rules

| Path | Created by | Modified by |
| --- | --- | --- |
| `docs/` | Phase 0 (done) | Any phase — update when behavior changes |
| `backend/app/domain/` | Phase 1 skeleton, Phase 6 EDL depth | Only with an ADR if the schema contract changes |
| `backend/worker/stages/` | Phase 1 + each pipeline phase | Stage owners only |
| `data/` | Runtime | Never committed; never edited by hand |
| `scripts/` | Phase 1 | Setup and diagnostics work only |

## 3. Backend module map

Capability-based; one directory per module listed in [ARCHITECTURE.md §4](ARCHITECTURE.md).

```
backend/app/modules/
├── projects/       project + source registry
├── ingest/         URL import, upload, ffprobe, audio extraction, proxies
├── transcription/  whisper runs, word timestamps, transcript persistence
├── ai/             prompts, chunking, scoring, metadata generation
├── vision/         frame sampling, face detection, framing suggestions
├── editing/        EDL construction/validation, cut, zoom, silence rules
├── captions/       ASS generation, styling, sync
├── rendering/      FFmpeg filter graphs, preview, export
├── jobs/           queue, state machine, progress, retries, checkpoints
├── media/          artifact storage, retention, cleanup
└── system/         diagnostics, resource monitor, settings
```

Each module exposes `service.py` (application use cases) and `repository.py` (persistence) — internals stay private to the module.

**Dependency rule:** `modules/X` may import `domain`, `ports`, and `application` primitives. It may **not** import `modules/Y` internals; cross-module needs go through ports or the application layer.

## 4. Frontend feature map

Feature-based folders (`features/<name>/`), each self-contained:

```
frontend/src/features/
├── dashboard/        project list, entry points
├── new-project/      source input + settings form
├── processing/       live progress, stage timeline, cancel/retry
├── clips/            gallery, preview player, clip actions
├── editor/           trim, caption, crop, effects, metadata panels
├── export/           resolution/profile choices, export job + download
├── settings/         AI models, threads, thresholds, profiles
└── diagnostics/      hardware report, capabilities, recommendations
```

Per feature: `components/`, `hooks/`, `api.ts`, `types.ts`, optional `store.ts`. Shared UI lives in `components/ui/` (shadcn) and `components/shared/`.

**Rules:**
- Only `lib/api.ts` performs network calls.
- Server state belongs to TanStack Query; ephemeral UI state to Zustand.
- Feature folders do not import from one another's `components/`; promote shared pieces instead.

## 5. Naming conventions

| Kind | Convention | Example |
| --- | --- | --- |
| Python files/modules | `snake_case` | `edl_validator.py` |
| Python classes | `PascalCase` | `EdlValidator` |
| Python functions/vars | `snake_case` | `build_filter_graph` |
| TypeScript files | `kebab-case` or feature convention | `clip-gallery.tsx` |
| React components | `PascalCase` | `ClipCard` |
| Constants | `UPPER_SNAKE` | `MAX_CONTEXT_TOKENS` |
| DB tables | `snake_case` plural | `jobs`, `transcripts` |
| IDs | prefixed ULID/UUID strings | `prj_…`, `job_…`, `clip_…` |
| Artifacts | `snake_case` + stage suffix | `transcript_v1.json`, `edl_v2.json` |
| ADRs | `NNN-kebab-decision.md` | `010-low-resource-sequential-processing.md` |

## 6. Git ignore policy

Committed: `backend/`, `frontend/`, `docs/`, `scripts/`, root files, `.vscode/settings.json`.

Ignored: `data/`, `venv/`, `.venv/`, `node_modules/`, `dist/`, `__pycache__/`, `.pytest_cache/`, `*.pyc`, `.env`, coverage output, Playwright artifacts, `*.log`.

## 7. Related documents

[ARCHITECTURE.md](ARCHITECTURE.md) · [technical/STORAGE.md](technical/STORAGE.md) · [development/CODING_STANDARDS.md](development/CODING_STANDARDS.md) · [development/SETUP.md](development/SETUP.md)
