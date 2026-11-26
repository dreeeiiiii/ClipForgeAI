# Storage

`STATUS: APPROVED`

**Authority for:** on-disk layout, artifact contracts, retention, and cleanup.
Related: [ADR-007](../decisions/007-non-destructive-editing.md) · [DATABASE.md](DATABASE.md) · [RESOURCE_MANAGEMENT.md](RESOURCE_MANAGEMENT.md)

---

P1-14 implements `Workspace` for startup/bootstrap/doctor/worker paths. It validates unresolved components and reparse points before canonicalization (including the root), rejects absolute/UNC/drive/ADS/device-name paths and hard-linked writes, and treats source paths as read-only. It creates projects/tmp and project containers without media writes. Scratch cleanup streams metadata, validates an entire candidate subtree before deleting, preserves fresh descendants and protected/link subtrees, logs removals, and never scans project source contents. `TMP_TTL_MINUTES=60` applies at worker startup; graceful shutdown removes ordinary scratch entries. Refused unsafe entries remain with warnings. Derived-artifact retention, media I/O and source acquisition remain later-phase work.

## 1. Principles

1. **Everything is disk-based and streamed** — no whole media files in memory.
2. **Sources are immutable** ([ADR-007](../decisions/007-non-destructive-editing.md)).
3. **Derived artifacts are disposable** — they can always be regenerated.
4. **Paths are validated** — nothing resolves outside the workspace.
5. **The database stores paths and hashes, never blobs.**

## 2. Directory layout

```
data/                                   # GITIGNORED
├── clipforge.db                        # SQLite (+ -wal, -shm)
├── tmp/                                # stage scratch — cleaned aggressively
│   ├── render_*.mp4.part
│   └── upload_*.part
└── projects/
    └── prj_01H.../
        ├── sources/
        │   ├── podcast.mp4             # immutable original
        │   └── source_meta.json        # ffprobe output
        ├── derived/
        │   ├── audio.wav               # normalized ASR input
        │   ├── preview_proxy.mp4       # 480p proxy
        │   └── frames/                 # sampled frames (vision, cleaned after use)
        ├── artifacts/
        │   ├── transcript_v1.json
        │   ├── analysis_chunks.json
        │   ├── highlights.json
        │   ├── ai_edits.json
        │   ├── social_meta.json
        │   ├── vision.json
        │   └── captions.ass
        ├── clips/
        │   └── clip_01H.../
        │       ├── edl_v7.json
        │       ├── preview.mp4
        │       └── exports/
        │           └── export_vertical_1080.mp4
        └── logs/
            ├── job_job_01H.log
            └── ffmpeg_job_01H.log
```

## 3. Artifact contract

Every artifact row in `artifacts` carries:

| Field | Meaning |
| --- | --- |
| `kind` | `source_meta`, `audio`, `transcript`, `analysis`, `highlights`, `ai_edits`, `social_meta`, `vision`, `captions`, `edl`, `preview`, `export` |
| `path` | Workspace-relative path |
| `sha256` | Content hash (cache key + integrity) |
| `size_bytes` | For disk preflight accounting |
| `schema_version` | Contract version of the content |
| `stage` | Producing pipeline stage |
| `created_at` | For retention decisions |

**Cache reuse rule:** a stage may skip work only if its declared cache key matches and all referenced artifacts exist with matching hashes.

## 4. Retention classes

| Class | Location | Cleanup policy |
| --- | --- | --- |
| **Protected** | `sources/` | Never auto-deleted. Only explicit user action. |
| **Regenerable** | `derived/`, `artifacts/` | Auto-cleaned when stale beyond `ARTIFACT_TTL_DAYS` (configurable) **and** not referenced by an active EDL version; safe to delete manually. |
| **User outputs** | `clips/*/exports/` | Kept until the user deletes them. |
| **Scratch** | `data/tmp/` | Cleaned at worker startup, after each stage, on cancellation, and by age (`TMP_TTL_MINUTES`). |
| **Logs** | `logs/` | Rotated by size/count; kept long enough to diagnose recent failures. |

Deleting `derived/` or `artifacts/` must never lose user-authored content: **user EDL edits live in the database**, not in disposable files.

## 5. Cleanup routines

| Trigger | Action |
| --- | --- |
| Worker startup | Remove stale `tmp/` beyond TTL; verify artifact existence; report missing |
| After each stage | Remove the stage's own temporaries |
| Cancellation / failure | Remove partial outputs of the interrupted stage |
| Periodic (configurable) | Prune regenerable artifacts past TTL; prune `job_events` past retention |
| Free-disk preflight failure | Suggest and (on confirmation) clear regenerable classes |

**Safety rules:** every deletion path must resolve inside `data/`; allow-list root prefixes; refuse symlinks/junctions pointing outside; never touch `sources/` automatically; log every automatic deletion with counts.

## 6. Path validation

```python
def resolve_in_workspace(path: str, root: Path) -> Path:
    p = (root / path).resolve()
    if not p.is_relative_to(root.resolve()):     # traversal attempt
        raise PathValidationError(path)
    if p.is_symlink() or any(part.is_symlink() for part in p.parents):
        raise PathValidationError(path)          # symlink escape
    return p
```

Applied to: uploads, artifact reads, file streaming endpoints, cleanup targets, and any path from a request body. See [SECURITY.md](SECURITY.md).

## 7. Streaming I/O rules

- Uploads stream in chunks to `tmp/upload_*.part`, then are renamed after validation.
- FFmpeg/ffprobe read/write files; never `read()` a whole media file into Python.
- Large JSON artifacts (transcripts) may be fully loaded — they are text and bounded.
- Range requests supported for preview streaming.

## 8. Disk accounting

- Free-space checks run at job preflight, before render, and periodically during long jobs.
- Refuse a stage whose projected output would drop free space below `DISK_FLOOR_BYTES` (default ≈ 5 GB `ESTIMATE`).
- Report per-project size in the UI (sources vs derived vs exports) so users can reclaim space knowingly.

## 9. Failure scenarios

| Scenario | Handling |
| --- | --- |
| Disk fills mid-render | Abort stage, clean partial, explain, offer retention cleanup |
| Artifact missing on resume | Treat as cache miss → re-run that stage only |
| Corrupt artifact JSON | Delete derived artifact, regenerate; never touch source |
| Cleanup targets outside workspace | Refuse and log loudly (security event) |
| Source file moved by user | Detect via hash/path check → prompt re-link or re-import |

## 10. Acceptance criteria

- [ ] `sources/` is never modified or auto-deleted (test + code review rule).
- [ ] Cleanup refuses any path resolving outside `data/`.
- [ ] `data/tmp/` is empty after worker shutdown and after a cancelled job.
- [ ] Deleting all regenerable artifacts then re-running a job reproduces the outputs.
- [ ] Free-disk preflight blocks a render that would breach the floor.
- [ ] No whole media file is loaded into Python memory.

## 11. Future improvements

Per-project storage quota · artifact dedup across projects · optional secondary storage root · one-click "reclaim space" with a preview of what would be removed.
