# Setup

`STATUS: IMPLEMENTED for Phase 1 foundation; media/AI setup remains deferred`

Windows-first instructions for the verified machine. P1-01 has created the environment template and backend requirement files. Typed settings, database migrations and Windows setup/start/doctor scripts are implemented.

Verified backend dependency setup from the repository root:

```powershell
python -m venv backend/venv
backend/venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
backend/venv/Scripts/python.exe -m pip check
```

Do not install media/AI packages or download models during foundation setup.

---

## 1. Verified environment

| Item | Detected state |
| --- | --- |
| OS | Windows 64-bit |
| CPU | AMD Ryzen 5 5500U (6C/12T) |
| RAM | ~7.3 GB usable — **close heavy apps before processing** |
| Python | **3.11.9** ✅ (Microsoft Store distribution) |
| Node / npm | ✅ installed (`C:\nvm4w\nodejs`) |
| Git | ✅ installed |
| FFmpeg 9.0.1 full build | ✅ `libass`, `libx264` present |
| Ollama | ✅ installed and running |
| yt-dlp | ❌ **not installed** (Phase 2 prerequisite) |
| Qwen3 1.7B | ❌ **not downloaded** (Phase 4) |
| Free disk | ~115 GB |

**Existing Ollama models:** `qwen3:8b` (5.2 GB), `qwen3-coder` (18 GB).
⚠️ `qwen3-coder` cannot fit in 7.3 GB RAM. **Do not delete models without explicit owner permission** — but do not select them as defaults.

## 2. Prerequisites to install

| Tool | Required for | Notes |
| --- | --- | --- |
| Python 3.11 | Backend | Present ✅ — use a **virtual environment** (Store Python works fine inside a venv) |
| Node.js + npm | Frontend | Present ✅ |
| FFmpeg + ffprobe | Media | Present ✅ — must be a **full build with libass** |
| Ollama | AI | Present ✅ — service must be running |
| yt-dlp | YouTube import | **Install in Phase 2**: `pip install yt-dlp` (in the venv) or `winget install yt-dlp` |
| Git | Version control | Present ✅ |

### Environment variables (`.env`)
Copy `.env.example` → `.env`. Keys (no secrets required):

```
CLIPFORGE_HOST=127.0.0.1
CLIPFORGE_PORT=8000
CLIPFORGE_DATA_DIR=./data
OLLAMA_HOST=http://127.0.0.1:11434
AI_MODEL=qwen3:1.7b
AI_CTX_TOKENS=3072
WHISPER_MODEL=base
WHISPER_COMPUTE=int8
FFMPEG_THREADS=4
RENDER_PROFILE=vertical_1080
PREVIEW_HEIGHT=854
SYSTEM_SAFETY_RESERVE_BYTES=1610612736
MAX_QUEUED_JOBS=5
TMP_TTL_MINUTES=60
LOG_LEVEL=INFO
```

Values are validated by typed settings on startup; invalid values fail fast with a clear message.

## 3. First-time setup (`scripts/setup.ps1`)

From the repository root:

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

Setup requires Python 3.11 and npm already on PATH. It creates an isolated venv, installs the pinned development/backend dependencies, runs `npm ci` and builds the frontend, preserves an existing `.env` (copies the example only if missing), and explicitly initializes/migrates the database. Stop the worker before setup; an active job lease blocks migrations. It prints the real hardware report and never downloads models or installs services.

`setup.ps1 -SkipInstall` reuses installed dependencies while rebuilding/verifying/migrating; it is for an existing checkout. `start.ps1` requires setup to have completed and runs one API plus one worker. Ctrl+C requests shutdown, with bounded termination if a child does not exit. A child failure stops its sibling.

The Vite development proxy reads CLIPFORGE_PORT from the root environment configuration, forwards the local development origin safely and leaves foreign origins for API rejection. Normal use runs no Vite process. `AI_MODEL` refuses qwen3:8b/qwen3-coder as defaults; diagnostics still list existing installations.

### Existing installation schema update

P2-02 adds migration `004_uploaded_sources`; P2-04 adds `005_source_import_jobs`; P2-05 adds `006_source_metadata`; P2-06 adds `007_audio_artifacts`. With the API and worker stopped, migrate using the existing environment. P2-06 uses the existing FFmpeg tool and adds no dependencies. P2-04 adds only the owner-approved `yt-dlp==2026.11.23` package; install that pin if it is not already present. Do not reinstall working Python/Node tools. From the repository root:

```powershell
# Only if the P2-04 dependency is not already installed:
.\backend\venv\Scripts\python.exe -m pip install yt-dlp==2026.11.23
Push-Location backend
try { & .\venv\Scripts\python.exe -m app.bootstrap } finally { Pop-Location }
```

Startup verifies the schema and refuses an outdated database; it does not migrate automatically. The upgrade preserves existing project/upload data. Defaults are `MAX_UPLOAD_BYTES=2147483648` (2 GiB cap), `DISK_FLOOR_BYTES=5368709120` (5 GiB initial safety-floor `ESTIMATE`) and `IMPORT_TIMEOUT_SECONDS=1800` (whole-child wall-clock policy limit). Existing `.env` files may omit these keys to use defaults. The [source API](../technical/API.md#p2-04-url-import) accepts raw video bodies or acknowledged JSON YouTube submissions. Run both API and worker for URL acquisition. P2-05 source inspection is an explicit queued API operation using the existing FFprobe tool, with PROBE_TIMEOUT_SECONDS=30 by default. Full ingestion UI and later processing remain later tasks; unsupported direct-stream/challenge cases fail clearly. No JS components or models are downloaded automatically.

## 4. Daily startup (`scripts/start.ps1`)

P2-06 audio extraction is another explicit queued [source API](../technical/API.md#p2-06-source-audio) operation after inspection. Run the API and worker; the default `AUDIO_TIMEOUT_SECONDS=1800` bounds source hashing, extraction and output validation. Existing `.env` files can omit this setting. Proxy generation, transcription and automatic pipeline chaining are not part of this checkpoint.

**Normal use (lowest RAM — default):**
```powershell
# 1. Build the frontend once
cd frontend; npm run build; cd ..

# 2. Start API + worker (FastAPI also serves dist/)
.\scripts\start.ps1
# → http://127.0.0.1:8000
```

**Frontend development only:**
```powershell
# Terminal A — API + worker
.\scripts\start.ps1
# Terminal B — Vite dev server (only while editing UI)
cd frontend; npm run dev
# → http://127.0.0.1:5173 (proxies /api to :8000)
```

Vite is **not** part of normal daily use — it costs RAM and the built app is served by FastAPI ([ARCHITECTURE](../ARCHITECTURE.md)).

**Diagnostics:** `.\scripts\doctor.ps1` prints the hardware/capability report; add `-Json` for the structured snapshot. It persists the report if an initialized database exists. Optional tools may be unavailable; diagnostic warnings explain what is unknown.

## 5. Resource guidance for this machine

- **Close browser tabs and other apps before long jobs.** Inspection found only ~0.7 GB free with a browser open.
- Keep `FFMPEG_THREADS=4` (or lower) so the UI stays responsive on 12 logical threads.
- Expect CPU-bound speeds — no GPU acceleration. All timing figures are `ESTIMATE` until benchmarks run ([RESOURCE_MANAGEMENT §8](../technical/RESOURCE_MANAGEMENT.md)).
- Ensure ≥ 5 GB free disk before a render (`DISK_FLOOR`).
- Model downloads are **manual and one-time**, Phase 4: `ollama pull qwen3:1.7b`. The app never auto-downloads.

## 6. Ports

| Port | Service |
| --- | --- |
| 8000 | FastAPI (API + built frontend) |
| 11434 | Ollama |
| 5173 | Vite dev (only in frontend dev) |

Bind to `127.0.0.1` only ([SECURITY](../technical/SECURITY.md)).

## 7. Verify installation

```powershell
python -c "import sys; print(sys.version)"     # 3.11.x
ffmpeg -version                                  # must include libass
ollama list                                      # models present
npm -v
git --version
```

Run `.\scripts\check.ps1` from the repository root. It checks dependencies, Ruff lint/format, strict mypy, pytest (benchmarks excluded), generated frontend types, ESLint, tsc, Vitest, production build and Playwright E2E. Browser tests use installed Microsoft Edge with one worker; setup does not download a browser. Verified in a clean source snapshot with a fresh venv and npm ci.

## 8. Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for: FFmpeg/libass missing, Ollama unreachable, PATH issues, Store-Python quirks, `EADDRINUSE`, SQLite lock errors, memory refusals, and yt-dlp breakage.

## 9. Related documents

[TECH_STACK.md](../TECH_STACK.md) · [RESOURCE_MANAGEMENT.md](../technical/RESOURCE_MANAGEMENT.md) · [development workflow](DEVELOPMENT_WORKFLOW.md)
