# Technology Stack

`STATUS: APPROVED (baseline) · PROPOSED (versions and model choices until benchmarked)`

This is the architectural baseline. Per §7 of the project brief: **document compatibility concerns and alternatives before changing anything here.**

---

## 1. Verified hardware profile

`STATUS: APPROVED — supersedes all earlier hardware assumptions`

Established by direct inspection of the target machine (see [PROJECT_STATUS.md](PROJECT_STATUS.md) for the probe record).

| Component | Detected value |
| --- | --- |
| CPU | **AMD Ryzen 5 5500U with Radeon Graphics** |
| Cores / threads | **6 physical / 12 logical** |
| Architecture | Zen 3, 15 W laptop APU — sustained boost is thermally limited |
| Installed RAM | 8 GB (2 × 4 GB) |
| Usable system RAM | **~7.3 GB** |
| Available RAM at inspection | **~0.7 GB** |
| GPU | **AMD Radeon Graphics (integrated)** |
| Dedicated VRAM | **None reported** |
| Shared GPU memory | Shares system RAM (`FVM` shared-memory region) |
| CUDA / NVENC | **Not available** |
| Storage | C: **~115 GB free** of ~476 GB |
| OS | Windows, 64-bit (Windows-first target) |

**Consequences that are architectural, not preferences:**

- CPU-first AI inference. `device="cpu"`, `compute_type="int8"`.
- No CUDA, no ROCm, no GPU hardware encoder in any default path.
- AMD AMF is compiled into the installed FFmpeg but is **unverified** on this iGPU — treat as `OPEN QUESTION`, never as an assumed capability.
- One heavy processing stage at a time — see [ADR 010](decisions/010-low-resource-sequential-processing.md).
- All performance numbers in this project are `ESTIMATE` until measured.

### Installed toolchain (detected)

| Tool | Version / path | Status |
| --- | --- | --- |
| Python | 3.11.9 | ✅ matches required 3.11 |
| Node / npm | installed (`C:\nvm4w\nodejs`) | ✅ |
| Git | installed | ✅ (repository initialized in Phase 1) |
| FFmpeg | **9.0.1 full build** (Gyan via WinGet) | ✅ `libass`, `libx264`, `libx265`, `libvpx` present |
| ffprobe | same build | ✅ |
| Ollama | installed | ✅ running service |
| yt-dlp | **not installed** | ❌ Phase 2 prerequisite |

### Installed Ollama models (do not delete without owner permission)

| Model | Size | Usable on 7.3 GB RAM? |
| --- | --- | --- |
| `qwen3:8b` | 5.2 GB | Not as a default — leaves no headroom alongside OS + FFmpeg |
| `qwen3-coder:latest` | 18 GB | **No.** Cannot fit in physical RAM |
| Qwen3 1.7B | — | **Not installed.** Download deferred to Phase 4 preflight |

> Deleting any existing model requires **explicit owner permission**. Recommend-only.

---

## 2. Frontend

`STATUS: APPROVED`

| Technology | Version target | Role |
| --- | --- | --- |
| React | 18.x | UI library |
| TypeScript | 5.x (strict) | Type safety |
| Vite | 5.x/6.x | Dev server + production build |
| Tailwind CSS | 3.x | Utility styling |
| shadcn/ui | current | Accessible component primitives (Radix + Tailwind) |
| React Router | 6.x/7.x | Client routing |
| Zustand | 4.x/5.x | Client UI state |
| TanStack Query | 5.x | Server state, caching, SSE-adjacent invalidation |

**Runtime decision:** during normal use, FastAPI serves the Vite `dist/` output as static files. Vite runs **only** while actively developing the frontend. This keeps the daily process footprint to API + worker + Ollama.

## 3. Backend

`STATUS: APPROVED`

| Technology | Version target | Role |
| --- | --- | --- |
| Python | 3.11 | Runtime (installed: 3.11.9) |
| FastAPI | 0.165.0 | HTTP API, SSE, static serving |
| Pydantic | 2.x | Validation, AI output schemas |
| SQLAlchemy | 2.x | ORM / Core |
| Alembic | 1.x | Migrations |
| SQLite | 3.x + WAL | Single-file database |

**Compatibility notes:**
- SQLite WAL allows concurrent readers with **one writer**. The worker is the primary writer; the API must keep write transactions short.
- Python 3.11 from the Microsoft Store distribution is confirmed working, but virtual-environment isolation is required (see [SETUP.md](development/SETUP.md)).

## 4. AI and media processing

`STATUS: PROPOSED — model choices are benchmark-gated`

| Technology | Role | Notes |
| --- | --- | --- |
| **Ollama** | LLM runtime | Local REST API, `keep_alive` lifecycle control |
| **Qwen3 1.7B (quantized)** | Initial LLM | `PROPOSED` default. ~q4 class. Fits alongside OS headroom |
| Qwen3 4B (quantized) | Optional LLM | Only after benchmarking; requires more free RAM |
| Qwen3 8B | **Non-default** | Installed but not a default: leaves insufficient headroom |
| **Faster-Whisper** | Transcription | `base` multilingual INT8 default; `small` multilingual optional upgrade |
| **FFmpeg / ffprobe** | Deterministic media | 9.0.1 full build, `libass` + `libx264` confirmed |
| **OpenCV** | Frame I/O, lightweight detection | Fallback detector |
| **MediaPipe** | Face/landmark detection | Preferred detector when it loads within memory budget |
| **PySceneDetect** | Scene boundaries | Optional, sampled-frame mode |
| **yt-dlp** | Authorized URL import | Owner-approved `2026.11.23` pin installed for P2-04; isolated, guarded extraction; no optional components/auto-updates |
| **ASS + libass** | Caption rendering | Confirmed available in installed FFmpeg |

### Deliberately rejected for MVP

LangChain, CrewAI, AutoGen, and any autonomous multi-agent framework — [ADR 005](decisions/005-ollama-provider.md) and [MVP_SCOPE §2](MVP_SCOPE.md). Direct Ollama HTTP calls with Pydantic validation are sufficient.

### Model selection constraints

- Quantized models only (4-bit class preferred on this machine).
- Proposed context window **2048–4096 tokens** (`ESTIMATE`, subject to testing).
- Structured JSON outputs, short specialized prompts, hierarchical transcript analysis.
- Sequential AI requests; one in flight at a time.
- Explicit model unloading between heavy stages, with verification.
- Non-thinking mode where the model supports it, for structured editorial tasks.
- **All model selection is configurable.** No model is hard-coded.

## 5. Infrastructure

`STATUS: APPROVED`

| Concern | Decision |
| --- | --- |
| Storage | Local filesystem; disk-based intermediate artifacts |
| Job queue | Persistent SQLite-backed table + dedicated Python worker |
| Progress transport | Server-Sent Events (one-directional, auto-reconnect) |
| Configuration | Environment-based (`.env`) with typed settings |
| Startup | Windows-first scripts (PowerShell); no containers |
| Concurrency | One API process, one worker, one heavy stage |
| Build output | Vite `dist/` served by FastAPI |

**Explicitly not used in MVP:** Docker, Redis, Kubernetes, microservices, message brokers, cloud services.

P1-13 adds the approved Playwright E2E tool as exact dev pin `@playwright/test==1.65.1` (npm syntax uses @1.65.1). It drives installed Microsoft Edge with one worker and an isolated API; no browser download is performed. It is not an application runtime dependency.

## 6. Testing and quality

`STATUS: APPROVED`

| Tool | Scope |
| --- | --- |
| Pytest (+ pytest-cov) | Backend unit, integration, contract tests |
| Vitest | Frontend unit tests |
| Playwright | End-to-end browser flows |
| Ruff | Python lint + format |
| mypy (recommended) | Python static typing |
| ESLint + Prettier | TypeScript lint + format |
| `tsc --noEmit` | Type checking |
| Git | Version control (repo initialized in Phase 1) |

Test tiering must account for hardware: small fixtures in CI-equivalent runs, benchmarks as a separate opt-in tier. See [TESTING_STRATEGY.md](development/TESTING_STRATEGY.md).

## 7. Alternatives considered

| Area | Chosen | Alternatives | Why not (for now) |
| --- | --- | --- | --- |
| LLM runtime | Ollama | llama.cpp server, LM Studio, vLLM | Ollama is simplest to operate locally; `AiProvider` port keeps it replaceable |
| LLM model | Qwen3 1.7B | Qwen3 4B, Llama 3.1 8B, Gemma 3 | 8B class leaves no RAM headroom; 4B pending benchmark |
| Transcription | Faster-Whisper | OpenAI Whisper, whisper.cpp, cloud STT | Best CPU/INT8 performance; cloud violates local-first |
| Transcription model | `base` | `small`, `medium`, `large-v3` | `large-v3` is not expected to run efficiently here (`ASSUMPTION`, benchmark before locking) |
| Database | SQLite WAL | PostgreSQL, DuckDB, JSON files | Single user, zero ops, ACID, survives restarts |
| Queue | SQLite table | Celery + Redis, RQ, ARQ | Extra service contradicts low-resource goal |
| Renderer | FFmpeg CPU | GStreamer, moviepy, Remotion | FFmpeg is the reference; `libx264` is universal and well understood |
| Encoder | `libx264` | NVENC, AMF, QSV | Hardware encoders unverified on this iGPU; must not be assumed |
| Captions | ASS + libass | Burned-in PIL draw, WebVTT | ASS gives real animation with GPU-free rendering |
| Progress | SSE | WebSocket, polling | Progress is one-directional; SSE is simpler and reconnects natively |
| Frontend state | Zustand + TanStack Query | Redux Toolkit, Jotai | Lower ceremony; clean server/UI state split |
| Architecture | Modular monolith | Microservices | Explicitly rejected for MVP scope and hardware |

## 8. Version pinning policy

P1-01 pins are in `backend/requirements.txt` and `backend/requirements-dev.txt`. The existing FastAPI 0.165.0 selection supersedes the initial 0.11x version target, without changing the approved architecture. Dependency resolution and installation were verified on Python 3.11/Windows, including native wheels; runtime API compatibility is verified by Phase 1 contract and browser tests. Alternatives: retain 0.11x or choose a newer stack only after contract tests. Direct dependencies are pinned; transitives currently resolve from those pins. P1-06 frontend pins are in package.json/package-lock.json (Vite 6.4.1, React 18.3.1, strict TypeScript 5.9.3, Tailwind 3.4.18). Radix Slot/cva/clsx/tailwind-merge support the approved shadcn button; Vite React plugin, type packages, PostCSS/autoprefixer, ESLint and TypeScript ESLint support the approved build/quality gates. Vitest runs without a browser DOM dependency. npm notes ESLint 9 is unsupported upstream; the pinned ESLint/TypeScript plugin combination passes current gates and can be upgraded together in a focused maintenance task. Media/AI pins remain deferred; media/AI dependencies to their owning phases. Uvicorn supplies the server, pydantic-settings typed environment configuration, and httpx in-process API tests; the remaining packages implement the already approved ORM, migrations and quality gates. No new service or model is installed.

- Pin exact versions in `requirements.txt` / `package-lock.json` once Phase 1 initializes.
- Record any upgrade that changes an approved decision as a new ADR.
- Never change this file and an ADR in ways that contradict each other without updating both.

## 9. Related documents

[ARCHITECTURE.md](ARCHITECTURE.md) · [technical/RESOURCE_MANAGEMENT.md](technical/RESOURCE_MANAGEMENT.md) · [development/SETUP.md](development/SETUP.md) · [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)
