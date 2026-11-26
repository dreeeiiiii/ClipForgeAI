# Troubleshooting

`STATUS: APPROVED — known failure modes and fixes`

Windows-first, verified machine. Cross-reference [ERROR_HANDLING](../technical/ERROR_HANDLING.md) for the error-code taxonomy.

---

## 1. FFmpeg / captions

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ffmpeg not recognized` | PATH missing | Add `...\ffmpeg-9.0.1-full_build\bin` to PATH, restart terminal |
| Captions missing in output | **libass absent** in the build | Reinstall a **full** build (Gyan). Verify: `ffmpeg -version` should list `libass`. Diagnostics hard-fail on this |
| `Unable to find a suitable output format` | Bad/missing output path | Check the job log's recorded command |
| Render fails with filter error | Malformed filter args | This is a bug — capture the logged command; never "fix" by interpolating user text |
| Very slow 1080×1920 export | CPU-only `libx264` | Expected on this hardware. Lower `FFMPEG_THREADS` won't help speed; use the 720×1280 profile for drafts. Real numbers come from benchmarks B10/B11 |

## 2. Ollama / AI

| Symptom | Cause | Fix |
| --- | --- | --- |
| `OLLAMA_UNREACHABLE` | Service not running | Start Ollama; check `ollama list` responds |
| `MODEL_NOT_INSTALLED` | `qwen3:1.7b` not pulled | `ollama pull qwen3:1.7b` **manually** — the app never auto-downloads |
| Model selected but system thrashes | Selected `qwen3:8b` or `qwen3-coder` on 7.3 GB | Choose the 1.7B default. `qwen3-coder` (18 GB) **cannot fit in RAM** |
| AI responses invalid JSON | Small model/schema mismatch | Expected path: ≤2 retries then degraded result. Check job warnings for `ai_degraded` |
| Slow generation | CPU inference, ~1.7B class | Expected; all timing is `ESTIMATE` until benchmarked |
| Memory stuck high after AI stage | Model not unloaded | Verify with `ollama ps`; unload via `keep_alive=0`. The worker halts rather than proceeding if unload can't be verified |

**Do not delete installed models without explicit owner permission.**

## 3. Memory / performance

| Symptom | Cause | Fix |
| --- | --- | --- |
| Job stuck in `waiting_memory` | Available RAM below reserve + need | Close browser tabs and heavy apps; check the Status bar; Retry (automatic backoff also applies) |
| `available ~0.7 GB` reported | Other apps holding memory | Normal on this machine — free memory before long jobs |
| System feels hung during render | Swap thrashing | The dynamic gate should prevent this; if it happens, cancel the job and check `FFMPEG_THREADS` |
| Whisper and Ollama both resident | Lifecycle bug | Report it — this violates ADR-010; check worker logs for unload verification |
| Repeated `waiting_memory` loops | Thresholds too aggressive for current load | Lower workload, or adjust `SYSTEM_SAFETY_RESERVE_BYTES` **with awareness** that Windows virtual memory is not the plan |

## 4. Disk / storage

| Symptom | Cause | Fix |
| --- | --- | --- |
| `DISK_LOW` | Free space below floor | Free space, or run retention cleanup of regenerable artifacts (never `sources/`) |
| `data/tmp` grows | Interrupted runs | Worker cleans on startup; delete `data/tmp/*` manually if the worker is stopped |
| Import fails silently | Upload interrupted | Check size cap and free space; re-import |

## 5. Database

| Symptom | Cause | Fix |
| --- | --- | --- |
| `SQLITE_BUSY` errors | Write contention | Usually transient (busy_timeout retries); if persistent, ensure only one worker is running |
| Job stuck `running` after crash | Orphaned lease | Restart the worker — startup reconciliation resets to the last checkpoint |
| Integrity check failure | Corrupt DB | **Do not delete it.** Stop the worker, copy `clipforge.db*` aside, restore from backup, report |
| Migration fails | Worker holding a write lock | Stop the worker, re-run migration |

## 6. Import (yt-dlp)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `yt-dlp not found` | Not installed (known) | Phase 2 prerequisite: `pip install yt-dlp` in the venv |
| URL rejected | SSRF/host allow-list | Only public `http/https` URLs; private/loopback targets are blocked by design |
| Import suddenly fails | Site/extractor change | Update `yt-dlp`; this is an external dependency risk (recorded in [OPEN_QUESTIONS](../OPEN_QUESTIONS.md)) |
| Download fails mid-way | Network | Retry; partial files are cleaned |

## 7. Frontend / dev server

| Symptom | Cause | Fix |
| --- | --- | --- |
| Blank page at :8000 | Frontend not built | `cd frontend; npm run build` then restart the API |
| `EADDRINUSE` | Port occupied | `netstat -ano | findstr :8000` → stop the process or change `CLIPFORGE_PORT` |
| Vite can't reach API | Proxy not running | Start `scripts/start.ps1` (API) — Vite proxies `/api` to :8000 |
| Stale UI after a change | Cached build | Rebuild; hard-refresh (Ctrl+Shift+R) |
| Type errors after schema change | Generated types stale | Regenerate TS types from the Pydantic schemas |

## 8. Environment

| Symptom | Cause | Fix |
| --- | --- | --- |
| Store Python venv oddities | Microsoft Store Python | Works in a venv; ensure `py -3.11 -m venv backend\venv` |
| `ffmpeg -hwaccels` lists cuda/amf | Build capability, not hardware | **Does not mean hardware encode works.** Treat encoders as unavailable until diagnostics verify them; CPU `libx264` is the assumed path |
| Node version mismatch | nvm4w default | Use the Node version pinned for Phase 1 |

## 9. Getting help from logs

1. Job log: `data/projects/<project_id>/logs/job_<job_id>.log` — includes stage transitions and the FFmpeg command.
2. Worker/API logs: `LOG_LEVEL=DEBUG` for detail.
3. Copy the `trace_id` from the error card — it correlates UI error → server log.
4. Diagnostics page → "Copy report" captures hardware + capabilities + warnings.

## 10. Reporting an issue

Include: error `code`, `trace_id`, job id, stage, the hardware snapshot, log excerpt, and what you expected. Never paste full transcripts or media.
