# MVP Scope

`STATUS: APPROVED`

**This document is the scope boundary.** Anything not listed under §1 during the MVP is out of scope and requires explicit owner approval plus an ADR before work begins.

Requirements are numbered in the [PRD](PRD.md); tasks are tracked in [TASKS.md](TASKS.md).

---

## 1. In scope for MVP

### 1.1 Application shell
- Local-first web application, Windows-first startup.
- Modern dashboard, local project management, project recovery.
- React + TypeScript + Vite frontend; FastAPI backend serving the compiled frontend during normal use.
- Environment-based configuration; SQLite with WAL for all persistent state.

### 1.2 Hardware diagnostics — Phase 1
- Detect: exact CPU model, physical/logical cores, total and available RAM, GPU model, dedicated VRAM, shared GPU memory, available disk space, FFmpeg capabilities, hardware encoder availability, Ollama connectivity, installed Ollama models.
- Distinguish **dedicated VRAM** from **shared system memory**.
- Recommend processing settings from *detected* capabilities.
- Do **not** auto-download large models.

### 1.3 Source ingestion
- Authorized YouTube URL import (`yt-dlp`).
- Local video upload.
- Metadata extraction (`ffprobe`).
- Audio extraction.
- Preview proxy generation (480p default).

### 1.4 Transcription
- Faster-Whisper, **Base multilingual INT8** default; **Small multilingual** optional upgrade.
- Configurable CPU thread count; low-memory inference settings.
- Word-level timestamps.
- Language: English, Filipino, Taglish evaluation; `auto` detection.
- Voice activity detection where appropriate.
- Transcript persisted as structured, queryable artifacts.

### 1.5 AI highlight intelligence
- Ollama with **Qwen3 1.7B quantized** as the proposed initial model; **Qwen3 4B** optional after benchmarking; all model selection configurable.
- Structured JSON output validated by Pydantic schemas.
- Hierarchical transcript analysis using transcript segment IDs — never a full transcript in one prompt.
- Proposed context window **2048–4096 tokens**, subject to testing.
- Highlight candidate generation, editorial scoring, deduplication, timestamp validation.
- Specialized prompt responsibilities: Content Analyst, Highlight Selector, Retention Strategist, Creative Director, Caption Director, Social Media Copywriter, Quality Reviewer — implemented as prompts and functions, **not** autonomous agents.

### 1.6 Editing engine
- Versioned [EDL](technical/EDL_SPECIFICATION.md) defined **before** the rendering engine.
- Automatic 9:16 reframing; face detection and tracking; speaker-aware cropping with center-crop fallback.
- Silence removal, jump cuts, rule-based smart zooms, audio normalization.
- Animated captions (ASS + libass) with style presets.
- On-screen hooks, YouTube title/description, Facebook Reels description, hashtags.
- Non-destructive throughout.

### 1.7 Rendering
- FFmpeg-based, disk-based, streaming decode.
- Configurable encoder thread count; CPU encoder baseline (`libx264`).
- Preview render at 480p; export at **1080 × 1920** MP4 with a **720 × 1280** lower-resource option.
- No assumption of GPU hardware encoding.

### 1.8 Editing workspace
- Generated clips gallery; video preview.
- Basic non-destructive editing: trim, caption correction, caption styling, crop correction, effect toggles, metadata editing.
- Not a full nonlinear editor.

### 1.9 Jobs, reliability, resources
- Persistent background worker; SQLite-backed queue.
- Real-time progress via Server-Sent Events.
- Status, progress, error, cancellation, retry, checkpointing, artifact persistence, cache invalidation.
- Dynamic system-wide memory management with a configurable initial system safety reserve (~1.5 GB, subject to benchmarking).
- Hardware-aware processing profiles (Low-resource is the primary MVP target).
- Low-memory safeguards as enumerated in [RESOURCE_MANAGEMENT.md](technical/RESOURCE_MANAGEMENT.md).

### 1.10 Quality and testing
- Pytest, Vitest, Playwright, Ruff, ESLint, Prettier, TypeScript type checking.
- Tiered test fixtures appropriate to low-resource hardware.

---

## 2. Explicitly excluded from MVP

`STATUS: APPROVED — DO NOT IMPLEMENT`

- Automatic Facebook posting
- Automatic YouTube posting
- Social media scheduling
- Content calendars
- Social media analytics
- Cloud deployment
- Multi-user authentication
- Payments and subscriptions
- Mandatory paid APIs
- AI-generated B-roll
- AI-generated voiceovers
- Full professional timeline editing comparable to CapCut or Premiere Pro
- Autonomous multi-agent frameworks
- Microservices
- Kubernetes
- Docker
- Redis
- Parallel execution of multiple heavy processing stages
- Large vision-language models
- Guaranteed advanced speaker diarization (feature is `FUTURE`/best-effort, non-blocking)

## 3. Deferred to future phases

| Item | Notes |
| --- | --- |
| Automatic publishing | Requires OAuth handling + platform API review |
| Scheduling / content calendar | New domain entirely |
| Analytics | Requires posting pipeline first |
| Advanced timeline editing | Large UI investment |
| Performance-driven AI improvements | Depends on hardware upgrade |

## 4. The first working milestone (vertical slice)

`STATUS: APPROVED — PRIORITY ORDER`

```
Local video upload
  → audio extraction
  → Faster-Whisper transcription (word timestamps)
  → Ollama highlight selection
  → validated EDL
  → vertical reframing (center-crop fallback acceptable)
  → animated captions
  → MP4 export
```

Rules for this milestone:
- The foundational **EDL schema is defined before the rendering engine is implemented**.
- The LLM references **transcript segment and word IDs**; it never invents timestamps.
- Advanced effects and speaker detection **must not** block it.

## 5. MVP acceptance criteria

`STATUS: APPROVED`

The MVP is complete when a user can:

1. Start the application locally.
2. Open the website in a browser.
3. Import an authorized video or upload a local file.
4. Generate at least one coherent ~60-second highlight.
5. Receive a vertical video with synchronized animated captions.
6. Receive appropriate automatic framing and editing effects.
7. Preview the result.
8. Modify basic editing settings.
9. Receive a hook, title, description, and hashtags.
10. Export a playable 1080 × 1920 MP4.
11. Complete the workflow **without any mandatory paid AI API**.
12. Recover from common processing failures without restarting the entire pipeline.

Plus the hardware condition:

13. The full workflow completes on the verified 7.3 GB RAM / no-discrete-GPU machine within the configured system safety reserve, with no OS-level out-of-memory termination.

## 6. Scope change process

1. Open an entry in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) or a task in [TASKS.md](TASKS.md).
2. Get explicit owner approval.
3. Write an ADR if it changes an architectural decision.
4. Update this document, [ROADMAP.md](ROADMAP.md), and [PROJECT_STATUS.md](PROJECT_STATUS.md).

Silent scope creep is a process failure.
