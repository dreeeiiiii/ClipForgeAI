# Architecture

`STATUS: APPROVED` · Authority for system structure and module boundaries.

Related ADRs: [001 modular monolith](decisions/001-modular-monolith.md) · [002 local-first](decisions/002-local-first.md) · [003 SQLite](decisions/003-sqlite-database.md) · [004 job queue](decisions/004-persistent-job-queue.md) · [009 single worker](decisions/009-single-worker-concurrency.md) · [010 low-resource sequential processing](decisions/010-low-resource-sequential-processing.md)

---

## 1. Summary

A **modular monolith** with lightweight clean-architecture layering, plus **one separate persistent background worker**. Three OS processes total in normal operation, one heavy stage at a time.

- The API process also serves the compiled React frontend, so daily use needs no dev server.
- The worker owns every long-running operation and communicates state through SQLite and Server-Sent Events.
- Ollama runs as its own service and is loaded/unloaded on demand by the worker.
- FFmpeg, ffprobe, and yt-dlp run as **isolated child processes** so their memory is fully reclaimable.

```
Normal-use process footprint:
  1× python.exe      FastAPI (API + static frontend)      small
  1× python.exe      background worker                    small, spawns children
  1× ollama_app.exe  model server                        loaded only during AI stages
  N× ffmpeg.exe      spawned per stage, exits after        reclaimed on exit
```

## 2. High-level component diagram

```mermaid
flowchart TB
    subgraph Browser["Browser (localhost)"]
        UI["React + TypeScript + Vite SPA<br/>feature-based modules"]
    end

    subgraph API["Process 1 — FastAPI"]
        R["HTTP routes<br/>/api/v1"]
        S["SSE event stream"]
        STATIC["Static frontend<br/>(npm run build output)"]
        GW["API / Application layer<br/>DTOs, validation, authz-free"]
    end

    subgraph DB["SQLite (WAL mode)"]
        SQL[("projects · jobs · transcripts<br/>clips · EDLs · artifacts · events")]
    end

    subgraph W["Process 2 — Background worker"]
        SCH["Heavy-stage scheduler<br/>one slot, dynamic memory gate"]
        PIPE["Processing pipeline<br/>16 ordered stages"]
        SUB["Isolated subprocesses<br/>ffmpeg · ffprobe · yt-dlp · whisper"]
        OLL["Ollama client<br/>structured JSON + validation"]
    end

    subgraph O["Process 3 — Ollama service"]
        MODEL["Qwen3 1.7B (q4)<br/>load → use → unload"]
    end

    FS[("Local filesystem<br/>sources · artifacts · renders<br/>disk-based, streamed")]

    UI -->|REST| R
    UI -->|EventSource| S
    UI --- STATIC
    R --> GW
    GW --> SQL
    GW --> S
    S -->|progress events| SQL
    W <-->|SQLite WAL<br/>(single writer discipline)| SQL
    SCH --> PIPE
    PIPE --> SUB
    PIPE --> OLL
    OLL --> MODEL
    PIPE --- FS
    SCH -.->|"preflight: available RAM,<br/>disk, encoder"| W
```

## 3. Layering

Lightweight clean architecture — dependencies point inward. No speculative abstractions.

```
frontend/  feature folders → components → api client → zustand/tanstack-query
              │
backend/   routes (delivery)  →  services (application)  →  domain (pure)
              │                        │                        │
            FastAPI              use-cases, DTOs          entities, EDL schema,
            Pydantic             orchestration            validation rules
                                                             │
                                            ports (interfaces) ←→ adapters (impl)
                                                             │
                                       infrastructure: SQLAlchemy, FFmpeg,
                                       Whisper, Ollama, filesystem, subprocess
```

| Layer | Contains | May depend on |
| --- | --- | --- |
| **Domain** | EDL schema, scoring rules, validation, entities | Nothing (pure Python) |
| **Application** | Use cases, orchestration, DTOs | Domain, ports |
| **Ports** | Abstract interfaces (`Transcriber`, `AiProvider`, `VideoRenderer`, `JobStore`, …) | Domain |
| **Adapters** | Faster-Whisper, Ollama, FFmpeg, SQLAlchemy, filesystem | Ports |
| **Delivery** | FastAPI routers, Pydantic request/response models | Application |

Adapters are selected at composition root via simple constructor injection. `Strategy` is used wherever behavior must be swappable (AI provider, renderer profile, framing method).

## 4. Module boundaries

Feature-based on the frontend, capability-based on the backend.

| Module | Owns | Key ports |
| --- | --- | --- |
| `projects` | Project CRUD, source registry | `ProjectRepository` |
| `ingest` | URL import, upload, `ffprobe` metadata, audio extraction, proxies | `SourceImporter`, `MediaInspector` |
| `transcription` | Whisper runs, word timestamps, transcript persistence | `Transcriber` |
| `ai` | Ollama calls, prompts, chunking, scoring, metadata generation | `AiProvider` |
| `vision` | Frame sampling, face detection, framing suggestions | `FramingAnalyzer` |
| `editing` | EDL construction and validation, cut/zoom/silence rules | `EdlRepository` |
| `captions` | ASS generation, styling, sync | `CaptionRenderer` |
| `rendering` | FFmpeg filter-graph assembly, preview and export | `VideoRenderer` |
| `jobs` | Queue, state machine, progress, retries, checkpoints | `JobStore` |
| `media` | Storage layout, artifacts, retention, cleanup | `ArtifactStore` |
| `system` | Diagnostics, resource checks, settings | `ResourceMonitor` |

**Rule:** a module may not reach into another module's internals; it calls the other module's application interface or a port. Shared kernel is limited to `domain` types (EDL, IDs, error codes).

## 5. Data and control flow

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant DB as SQLite (WAL)
    participant W as Worker
    participant F as FFmpeg child
    participant O as Ollama

    U->>API: POST /projects/1/jobs (type=pipeline)
    API->>DB: insert job (queued)
    API-->>U: 202 + job id
    U->>API: GET /api/v1/events (SSE)

    W->>DB: claim next queued job (atomic)
    loop each stage
        W->>W: preflight: available RAM ≥ reserve + est. need
        alt memory insufficient
            W->>DB: status=waiting_memory, human-readable reason
            W-->>U: SSE waiting_memory
            W->>W: backoff, re-measure
        else ok
            W->>DB: stage=running, checkpoint started
            W->>F: subprocess ffmpeg / whisper, streamed and disk-based
            W->>O: POST /api/generate (structured JSON, 1 request)
            O-->>W: candidate JSON
            W->>W: Pydantic validate (≤2 retries, else degrade)
            W->>DB: persist artifact + checkpoint
            W->>O: unload model (keep_alive=0) + verify unloaded
        end
    end
    W->>DB: status=completed, artifacts linked
    API-->>U: SSE completed → gallery refresh
```

Key control rule: **the AI proposes, the domain validates, deterministic code executes.** No LLM output reaches a subprocess as a command line.

## 6. Job execution model

| Property | Value |
| --- | --- |
| Concurrency | 1 heavy stage globally (see ADR 009/010) |
| Queue | SQLite table, atomic claim (`UPDATE … WHERE status='queued'` ordered by priority/created) |
| State machine | `queued → preflight → running → checkpointed → … → completed / failed / cancelled / waiting_memory` — full definition in [JOB_QUEUE.md](technical/JOB_QUEUE.md) |
| Progress | Stage-level percentage + step counter, persisted then pushed over SSE |
| Cancellation | Cooperative flag checked between stages and at FFmpeg progress callbacks |
| Recovery | On worker start, any `running` job is reset to its last checkpoint |
| Isolation | Heavy work in child processes; worker process memory stays flat |

## 7. Memory architecture (hardware-driven)

The verified machine has **7.3 GB usable RAM and no discrete GPU**. This is an architectural constraint, not an operational detail.

```mermaid
flowchart LR
    A["Stage preflight"] --> B["Measure available physical RAM<br/>+ all process footprints<br/>+ shared GPU memory"]
    B --> C{"available ≥ system safety reserve<br/>+ estimated stage need?"}
    C -->|No| D["waiting_memory<br/>human-readable explanation<br/>backoff and retry"]
    D --> B
    C -->|Yes| E["Acquire heavy slot"]
    E --> F["Run stage in isolated subprocess"]
    F --> G["Release subprocess, reclaim RAM"]
    G --> H["Checkpoint artifact"]
    H --> I{"next stage?"}
    I --> A
```

- Only **one** heavy AI model resident at a time: Whisper **or** Ollama, never both.
- Model lifecycle is explicit: load → use → **unload and verify unloaded** → next stage.
- Fixed memory budgets are **not** trusted. Budgets are computed per stage from live measurements with a configurable initial system safety reserve (~1.5 GB, `ESTIMATE`, subject to benchmarking).
- Windows virtual memory is never the plan for insufficient physical RAM.

Full detail: [RESOURCE_MANAGEMENT.md](technical/RESOURCE_MANAGEMENT.md).

## 8. Storage architecture

Everything is disk-based and streamed; no whole video in RAM. Layout, artifact contracts, and retention rules are owned by [STORAGE.md](technical/STORAGE.md). Database schema is owned by [DATABASE.md](technical/DATABASE.md).

P1-07 implements the frontend network boundary and providers. `scripts/generate_types.py` derives HTTP boundary types directly from Pydantic models; `--check` detects drift. Queries own server state; Zustand currently owns navigation visibility only.

## 9. Frontend architecture

Feature-based folders; one folder per feature containing its components, hooks, store slices, and types. Server state lives in TanStack Query; UI state in Zustand; routing in React Router. The API client is the only module allowed to call `fetch`.

Detail: [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md) and [design/UI_UX.md](design/UI_UX.md).

## 10. Extension points (designed, not built)

| Port | Implementations MVP must support | Future alternatives |
| --- | --- | --- |
| `AiProvider` | Ollama | Any OpenAI-compatible local runtime |
| `Transcriber` | Faster-Whisper CPU INT8 | Other Whisper variants |
| `VideoRenderer` | FFmpeg CPU `libx264` | Verified hardware encoders |
| `FramingAnalyzer` | Face detect + center-crop fallback | Better speaker models |
| `CaptionRenderer` | ASS + libass | Alternative renderers |

## 11. What the architecture deliberately rejects

Docker, Redis, Kubernetes, microservices, autonomous multi-agent frameworks, message brokers, and mandatory cloud services. Reasons are recorded in ADRs 001/002/009/010 rather than being re-litigated.

## 12. Tradeoffs

| Choice | Benefit | Cost |
| --- | --- | --- |
| Modular monolith | Simple deploy, no IPC | Requires discipline to keep module seams clean |
| SQLite + WAL | Zero ops, single file, survives restarts | One writer; multi-process access needs care |
| Subprocess isolation | Real memory reclamation on 7.3 GB | Process-spawn overhead, error plumbing |
| SSE for progress | Simple, auto-reconnecting, one-directional is enough | No client→server push on the same channel |
| Sequential heavy stages | Predictable memory ceiling | Longer wall-clock time (accepted for MVP) |
| Built frontend served by API | One less process in daily use | Rebuild step after UI changes |
