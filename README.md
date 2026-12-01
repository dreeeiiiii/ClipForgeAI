# ClipForge AI

A **local-first AI video editing application** that turns long-form video (podcasts, interviews, lectures) into publication-ready vertical short clips — using **Ollama** for editorial intelligence and **FFmpeg** for all media work, entirely on your own machine.

> ## Project status: Phase 2 - Acquisition, metadata and audio extraction verified
>
> **The foundation is runnable and verified.** FastAPI serves the frontend, diagnostics,
> database-backed health and SSE alongside a single worker. Project CRUD and streamed
> upload APIs and guarded queued YouTube acquisition are verified with controlled responses.
> Public direct combined streams are supported; live YouTube availability is unverified.
> Read-only FFprobe metadata inspection is available as an explicit queued API step.
> Normalized mono 16 kHz WAV extraction is an explicit queued step with verified caching.
> Proxy processing and the full ingestion UI remain later work.
> Phase 2 is authorized. No pipeline performance benchmarks exist.
>
> - Current status: [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md)
> - Task backlog: [`docs/TASKS.md`](docs/TASKS.md)
> - Start here if you're an AI agent: [`AGENTS.md`](AGENTS.md)

---

## Run the foundation

From the repository root in PowerShell:

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

Open `http://127.0.0.1:8000`. Run `.\scripts\doctor.ps1` for hardware diagnostics and `.\scripts\check.ps1` for all quality gates. Setup preserves an existing `.env` and never downloads models. See [SETUP](docs/development/SETUP.md) for details.

## Why

Commercial clip tools charge monthly fees, cap processing volume, and sell AI credits — and they upload your content to a cloud you don't control. ClipForge AI aims to be a personal alternative: **no subscription, no credits, no paid APIs, no cloud upload.**

## What it will do

1. Import an authorized YouTube URL or upload a local video.
2. Extract audio and transcribe with word-level timestamps (English, Filipino, Taglish).
3. Analyze the conversation locally with Ollama and pick the strongest standalone highlights.
4. Cut a ~60-second clip, reframe it to vertical 9:16, remove dead air, add animated captions and smart zooms.
5. Generate a hook, YouTube title/description, Facebook Reels description, and hashtags.
6. Preview, edit, and export a **1080 × 1920 MP4**.

All edits are non-destructive and stored in a versioned Edit Decision List (EDL); your source files are never modified.

## Target hardware (verified)

|         |                                                 |
| ------- | ----------------------------------------------- |
| CPU     | AMD Ryzen 5 5500U (6C/12T)                      |
| RAM     | **~7.3 GB usable**                              |
| GPU     | AMD integrated — **no CUDA, no dedicated VRAM** |
| OS      | Windows                                         |
| Storage | ~115 GB free                                    |

This is a **low-resource, CPU-first** design: one heavy processing stage at a time, dynamic memory management, streamed/disk-based media handling, and quantized AI models. See [`docs/technical/RESOURCE_MANAGEMENT.md`](docs/technical/RESOURCE_MANAGEMENT.md).

## Planned tech stack

| Layer      | Choice                                                                                                                    |
| ---------- | ------------------------------------------------------------------------------------------------------------------------- |
| Frontend   | React · TypeScript · Vite · Tailwind CSS · shadcn/ui · React Router · Zustand · TanStack Query                            |
| Backend    | Python 3.11 · FastAPI · Pydantic · SQLAlchemy · Alembic · SQLite (WAL)                                                    |
| AI / media | Ollama (Qwen3 1.7B quantized proposed) · Faster-Whisper (`base` INT8) · FFmpeg · OpenCV · MediaPipe · yt-dlp · ASS/libass |
| Runtime    | FastAPI serves the built frontend · one persistent worker · SSE progress · SQLite-backed job queue                        |

No Docker, Redis, Kubernetes, microservices, or agent frameworks in the MVP.

## Documentation

**Full index: [`docs/INDEX.md`](docs/INDEX.md)**

| Area                 | Start with                                                                                                                   |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Vision & goals       | [`docs/PROJECT_VISION.md`](docs/PROJECT_VISION.md) · [`docs/PROJECT_GOALS.md`](docs/PROJECT_GOALS.md)                        |
| Product requirements | [`docs/PRD.md`](docs/PRD.md) · [`docs/MVP_SCOPE.md`](docs/MVP_SCOPE.md)                                                      |
| Architecture         | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/TECH_STACK.md`](docs/TECH_STACK.md)                                  |
| Decisions            | [`docs/decisions/`](docs/decisions/) — ADR 000–010                                                                           |
| Technical specs      | [`docs/technical/`](docs/technical/) — pipeline, EDL, AI, rendering, security…                                               |
| Design               | [`docs/design/`](docs/design/)                                                                                               |
| Development          | [`docs/development/`](docs/development/) — setup, standards, testing, DoD                                                    |
| Planning             | [`docs/ROADMAP.md`](docs/ROADMAP.md) · [`docs/TASKS.md`](docs/TASKS.md) · [`docs/OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md) |

## Repository layout (foundation implemented)

```
backend/     FastAPI app, worker, adapters, migrations, tests
frontend/    React + Vite application
docs/        All project documentation (50 files)
scripts/     Windows startup and diagnostics scripts
data/        Runtime workspace — gitignored (sources, artifacts, renders)
```

## Roadmap at a glance

| Phase      | Focus                                      |
| ---------- | ------------------------------------------ |
| 0 ✅       | Planning and documentation                 |
| 1 complete | Foundation + hardware diagnostics          |
| 2          | Media ingestion                            |
| 3          | Transcription                              |
| 4          | AI highlight intelligence (+ benchmarks)   |
| 5          | **First end-to-end vertical video**        |
| 6          | Intelligent editing (framing, zooms, cuts) |
| 7          | Web editing workspace                      |
| 8          | Reliability and optimization               |
| 9          | MVP release                                |

Full detail with exit criteria: [`docs/ROADMAP.md`](docs/ROADMAP.md).

## Status honesty

- No benchmarks have been run. **Every performance figure in the docs is an estimate.**
- The media editing MVP is not built. The verified foundation includes diagnostics and system/job infrastructure; media workflows remain future work.
- Existing Ollama models on the machine (`qwen3:8b`, `qwen3-coder`) are _not_ defaults for this project.

## Licensing

**Undecided** — tracked as [Q-08](docs/OPEN_QUESTIONS.md).

## Contributing / working on this repo

Read [`AGENTS.md`](AGENTS.md) first, then [`docs/development/DEVELOPMENT_WORKFLOW.md`](docs/development/DEVELOPMENT_WORKFLOW.md). Import and edit only content you are authorized to use.
