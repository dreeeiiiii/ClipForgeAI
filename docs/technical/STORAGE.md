# Storage

`STATUS: APPROVED`

**Authority for:** on-disk layout, artifact contracts, retention, and cleanup.
Related: [ADR-007](../decisions/007-non-destructive-editing.md) · [DATABASE.md](DATABASE.md) · [RESOURCE_MANAGEMENT.md](RESOURCE_MANAGEMENT.md)

---

P1-14 implements `Workspace` for startup/bootstrap/doctor/worker paths. It validates unresolved components and reparse points before canonicalization (including the root), rejects absolute/UNC/drive/ADS/device-name paths and hard-linked writes, and treats source paths as read-only. It creates projects/tmp and project containers without media writes. Scratch cleanup streams metadata, validates an entire candidate subtree before deleting, preserves fresh descendants and protected/link subtrees, logs removals, and never scans project source contents. `TMP_TTL_MINUTES=60` applies at worker startup; graceful shutdown removes ordinary scratch entries. Refused unsafe entries remain with warnings. P2-02 adds initial upload acquisition as described below; P2-06 adds normalized audio artifacts and invocation-owned scratch cleanup; P2-08 implements the retention classifier, artifact registry endpoint and startup artifact verification described in §4/§5.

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

P2-06 registers normalized audio in the existing `artifacts` table. Migration 007 adds nullable indexed `cache_key` and versioned `metadata_json`; old rows are preserved. Actual audio names are unique `projects/<project_id>/derived/audio_art_<uuid>.wav`, with invocation-owned `tmp/audio_<uuid>.part` scratch. The logical `audio.wav` above describes the stage output, not an overwritable fixed name. See the [audio stage contract](PROCESSING_PIPELINE.md#p2-06-implemented-audio-stage) for validation and cache rules. Failure/cancellation removes only the current invocation's generated files. That checkpoint added no registry, scheduler or pruning; the read-only registry and retention classes arrived with P2-08 below, while automatic pruning remains P8-05. Confirmed project purge removes database metadata only and preserves source and derived disk files.

P2-07 registers 480p preview proxies in the same `artifacts` table with `kind='preview'` and `stage='generate_proxy'`, reusing migration 007's `cache_key` and `metadata_json` without a new migration. Actual proxy names are unique `projects/<project_id>/derived/preview_art_<uuid>.mp4`, with invocation-owned `tmp/proxy_<uuid>.part` scratch. The logical `preview_proxy.mp4` above describes the stage output, not an overwritable fixed name. See the [preview proxy stage contract](PROCESSING_PIPELINE.md#p2-07-implemented-preview-proxy-stage) for validation and cache rules. Failure/cancellation removes only the current invocation's generated files. Confirmed project purge still removes database metadata only and preserves source and derived disk files.

P2-08 implements the retention classification and read-only registry without a migration and without automatic pruning:

- `app/domain/retention.py` provides a pure `retention_class(relative_path)` that maps a workspace-relative path onto the classes below, mirroring `Workspace` component rules. Any `sources` component (case-insensitive, checked first) is `PROTECTED`; `tmp/*` is `SCRATCH`; `logs/*` and `projects/*/logs/*` are `LOGS`; `projects/*/derived/*` or `projects/*/artifacts/*` is `REGENERABLE`; `projects/*/clips/*` is `USER_OUTPUT`. Invalid/unknown shapes — absolute, UNC, drive, ADS, reserved device names, `..` components, overlong paths — return `None` and are therefore never deletable. Classification is computed at read time from the validated path, so it cannot drift from stored rows.
- `GET /api/v1/projects/{project_id}/artifacts` returns the registry: registered sources (always `protected`; the adapter refuses any source outside the sources container), registered artifacts with their computed `retention_class` (or `null` when unclassifiable), per-class totals and the effective `ARTIFACT_TTL_DAYS` (default 30). See [API](API.md#p2-08-artifact-registry).
- Worker startup runs `verify_registered_artifacts`, which logs registered artifacts whose files are missing or whose paths are invalid/junctioned; it never deletes anything. Physical pruning and TTL-driven cleanup belong to P8-05; until then `ARTIFACT_TTL_DAYS` is configuration only.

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
| Worker startup | Remove stale `tmp/` beyond TTL; verify artifact existence; report missing (P2-08: log-only, never deletes) |
| After each stage | Remove the stage's own temporaries |
| Cancellation / failure | Remove partial outputs of the interrupted stage |
| Periodic (configurable) | Prune regenerable artifacts past TTL; prune `job_events` past retention (P8-05; not implemented by P2-08) |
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

- P2-02 uploads stream in at most 64 KiB writes to exclusive `tmp/upload_<uuid>.part` files; signature inspection retains at most 4096 bytes and SHA-256 is incremental.
- After validation, `Workspace.publish_upload` publishes only a new generated `projects/<id>/sources/src_<uuid>.<ext>` name. A same-volume hard link atomically refuses any existing destination, then the scratch name is unlinked. No source is opened for writing or removed; ordinary `resolve(..., write=True)` still refuses all source paths. Client filenames are metadata only.
- Publication and receipt insertion run under the SQLite writer lock, rechecking that the project is not deleted. Purge removes source receipt rows and leaves all disk files intact. A process/storage failure between filesystem publication and database commit can leave a complete unreferenced source; it is preserved rather than automatically deleted. Cross-resource crash reconciliation is not implemented by P2-02.
- Failure, disconnect and cancellation remove the upload's scratch file. Unsafe or inaccessible scratch cleanup is refused and logged; existing TTL cleanup remains available. No failure path deletes an existing source.
- FFmpeg/ffprobe read/write files; never `read()` a whole media file into Python.
- Large JSON artifacts (transcripts) may be fully loaded — they are text and bounded.
- Range requests supported for preview streaming.

P2-05 inspection reads source files only. Hashing streams bounded chunks, FFprobe returns bounded metadata JSON, and validated facts persist in SQLite. No `source_meta.json` file is created or rewritten in the protected source container. The layout's metadata artifact remains a planned representation for later artifact registration. Failed, cancelled, timed-out or malformed inspection never removes or changes a source; project purge remains metadata-only.

## 8. Disk accounting

- Free-space checks run at job preflight, before render, and periodically during long jobs.
- Refuse a stage whose projected output would drop free space below `DISK_FLOOR_BYTES` (default ≈ 5 GB `ESTIMATE`).
- P2-02 enforces `DISK_FLOOR_BYTES=5368709120` (5 GiB, initial `ESTIMATE`) before upload creation and each bounded write. The upload cap is separately configurable with `MAX_UPLOAD_BYTES=2147483648` (2 GiB). Actual streamed bytes enforce the cap even without Content-Length. These are policy defaults, not throughput/memory benchmarks; later job/render preflights remain separate work.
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
