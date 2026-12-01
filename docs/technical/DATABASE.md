# Database

`STATUS: APPROVED`

**Authority for:** schema, WAL configuration, repository layer, and migration policy.
Related: [ADR-003](../decisions/003-sqlite-database.md) · [ADR-004](../decisions/004-persistent-job-queue.md) · [STORAGE.md](STORAGE.md) · [JOB_QUEUE.md](JOB_QUEUE.md)

---

P1-03 implements `001_foundation` (projects/jobs/artifacts) with explicit programmatic migration via `app.database.migrate_database`. Runtime verifies integrity and schema; it does not auto-migrate. Migration refuses an active job lease. Timestamps in SQLite are UTC epoch seconds; API boundaries convert them to ISO-8601. P1-04 adds `002_job_events`: append-only events have prefixed string IDs plus a monotonic integer sequence for replay ordering. P1-08 adds `003_system_snapshots`, storing the validated diagnostic payload as JSON plus capture time and recommended profile. Remaining tables arrive with their owning tasks.

## 1. Purpose

Single system of record for projects, sources, transcripts, clips, EDL versions, jobs, artifacts, and events. SQLite in WAL mode, accessed through SQLAlchemy 2.x with Alembic migrations.

**Never stores media blobs** — only paths, hashes, and metadata.

## 2. Entity relationship diagram

```mermaid
erDiagram
    PROJECT ||--o{ SOURCE : contains
    PROJECT ||--o{ JOB : has
    PROJECT ||--o{ CLIP : has
    SOURCE ||--o{ TRANSCRIPT : derived_from
    TRANSCRIPT ||--o{ TRANSCRIPT_SEGMENT : has
    TRANSCRIPT_SEGMENT ||--o{ TRANSCRIPT_WORD : has
    SOURCE ||--o{ VISION_ANALYSIS : has
    SOURCE ||--o{ HIGHLIGHT : candidate_from
    TRANSCRIPT ||--o{ HIGHLIGHT : candidate_from
    HIGHLIGHT ||--|| CLIP : materializes_as
    CLIP ||--o{ EDL_VERSION : has
    CLIP ||--o{ EXPORT : produces
    JOB ||--o{ STAGE_RUN : records
    JOB ||--o{ JOB_EVENT : emits
    JOB ||--o{ ARTIFACT : produces
    PROJECT ||--o{ SYSTEM_SNAPSHOT : has

    PROJECT {
        string id PK
        string name
        string status
        datetime created_at
        datetime updated_at
        json settings
    }
    SOURCE {
        string id PK
        string project_id FK
        string kind "youtube|upload"
        string original_ref
        string path
        string sha256
        int duration_ms
        int width
        int height
        float fps
        string ingest_status
    }
    TRANSCRIPT {
        string id PK
        string source_id FK
        string language
        string model
        int segment_count
        int word_count
        string artifact_path
        string status
    }
    TRANSCRIPT_SEGMENT {
        string id PK
        string transcript_id FK
        int idx
        int start_ms
        int end_ms
        float confidence
        string text
    }
    TRANSCRIPT_WORD {
        string id PK
        string segment_id FK
        int idx
        string text
        int start_ms
        int end_ms
        float probability
    }
    HIGHLIGHT {
        string id PK
        string project_id FK
        string transcript_id FK
        int start_ms
        int end_ms
        float score
        json signals
        string reject_reason
        bool deduped
        string status
    }
    CLIP {
        string id PK
        string project_id FK
        string highlight_id FK
        string title
        int target_duration_ms
        int active_edl_version
        string preview_path
        string status
    }
    EDL_VERSION {
        int version PK
        string clip_id FK
        int parent_version
        string created_by
        json document
        string schema_version
        datetime created_at
    }
    VISION_ANALYSIS {
        string id PK
        string source_id FK
        string mode
        string detector
        float confidence
        bool fallback_used
        string artifact_path
    }
    JOB {
        string id PK
        string project_id FK
        string type
        string status
        int priority
        int stage_index
        float progress_pct
        int checkpoint_stage
        string worker_id
        datetime lease_expires_at
        bool cancel_requested
        string error_code
        string error_message
        int attempts
        datetime created_at
        datetime updated_at
    }
    STAGE_RUN {
        string id PK
        string job_id FK
        string stage
        string status
        int attempt
        int duration_ms
        string error_code
        json metrics
        datetime started_at
        datetime ended_at
    }
    JOB_EVENT {
        string id PK
        string job_id FK
        string type
        json payload
        datetime created_at
    }
    ARTIFACT {
        string id PK
        string job_id FK
        string stage
        string kind
        string path
        string sha256
        int size_bytes
        string schema_version
        datetime created_at
    }
    EXPORT {
        string id PK
        string clip_id FK
        string profile
        string path
        int width
        int height
        int duration_ms
        string sha256
        string status
        datetime created_at
    }
    SYSTEM_SNAPSHOT {
        string id PK
        string recommended_profile
        json capabilities
        json memory
        json gpu
        datetime captured_at
    }
```

## 3. Connection configuration

Every connection:

```python
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;
PRAGMA busy_timeout=5000;
PRAGMA temp_store=MEMORY;
```

- Engine: SQLAlchemy 2.x, `check_same_thread` handled by the pool.
- **Single-writer discipline:** the worker owns long write transactions; API writes are short.
- Retry-on-`SQLITE_BUSY` with bounded backoff lives in the repository layer only.
- Integrity check (`PRAGMA integrity_check`) at startup; failure is reported, not auto-"repaired" by deleting the file.

## 4. Tables

| Group | Tables |
| --- | --- |
| Projects | `projects`, `project_settings` (or JSON column) |
| Media | `sources`, `transcripts`, `transcript_segments`, `transcript_words`, `vision_analyses` |
| Editorial | `highlights`, `clips`, `edl_versions`, `exports` |
| Operations | `jobs`, `stage_runs`, `job_events`, `artifacts` |
| System | `system_snapshots`, `settings` |

### Notes

- **`transcript_words` is the largest table.** A 2-hour podcast ≈ 10k–20k words. Index on `(segment_id, idx)` and consider bulk-insert in a single transaction. Word rows are read-heavy and never updated.
- **`edl_versions.document` is JSON** — validated by Pydantic before write, indexed on `(clip_id, version)`. The active version is a pointer on `clips`.
- **`job_events` is append-only** and the main growth risk among operational tables; prune beyond a configurable retention window.
- **Soft delete** for `projects` (`deleted_at`) so accidental deletion is recoverable before a user-confirmed purge.

## 5. Repository layer

P2-01 adds `ProjectRepository`, implemented by `SqliteProjectRepository`, and a project service wired at the composition root. It uses existing foundation columns; no schema migration. New IDs combine a fixed-width epoch-nanosecond prefix and UUID for sortable, collision-resistant IDs. Short writes use `BEGIN IMMEDIATE` and bounded locked-database retry. Soft deletion preserves metadata; confirmed purge deletes dependent artifact/event/job rows before the project, transactionally, and never touches disk files. Deletion refuses nonterminal jobs/live leases; enqueue checks the project is not deleted in the same writer transaction, preventing deletion/enqueue races. P2-01 API contracts, SQLite integration tests and generated contracts pass the full quality gates; see [PROJECT_STATUS](../PROJECT_STATUS.md).

P2-02 adds forward-only migration `004_uploaded_sources`. It creates `sources` upload receipts with `id`, indexed `project_id` FK, `kind`, `original_ref` (display filename), unique workspace-relative `path`, `sha256`, `size_bytes`, `media_type`, `ingest_status` and UTC epoch `created_at`. Media dimensions/duration/fps and other import kinds remain later tasks. `uploaded` means received and signature-checked, not inspected or ready for processing. `DiskUploadStore` persists receipts and publishes new source files under `BEGIN IMMEDIATE`, with a fresh nondeleted-project check; concurrent deletion uses the same writer lock. Purge removes receipt rows before the project without touching files. Existing databases must be explicitly migrated with the worker stopped; startup remains verify-only.

P2-08 adds the `SqliteArtifactRegistry` read model over existing `sources`/`artifacts` rows with **no schema migration**. Retention classes are derived at read time from validated workspace-relative paths, not stored, so no column can drift and no backfill is needed. Confirmed purge already removes artifact rows before the project; disk files (sources and derived) remain untouched as before.

P2-04 adds forward-only migration `005_source_import_jobs`: `jobs.input_json` defaults to `{}` for existing rows; `sources.job_id` is a nullable FK with a unique index (existing uploads remain null). Import input stores only the canonical source URL, explicit permission acknowledgement, notice version and acknowledgement time. The worker's `ingest_youtube` job publishes `kind=youtube`, `ingest_status=downloaded` receipts with source/job association, path, hash and size. This is acquisition provenance, not media-inspection metadata. Publication verifies active worker ownership and cancellation inside the writer transaction. Retry after interrupted completion reuses the job's source only after hash verification. Purge order is source rows → jobs → project, after dependent artifact/event rows, with no file deletion. Cancellation requests commit an event with the flag update. Migration preservation and FK integrity are tested on the prior upload schema.

```python
class ProjectRepository(Protocol):
    def create(...) -> Project: ...
    def get(id) -> Project | None: ...
    def list() -> list[Project]: ...
    def delete(id, *, purge: bool) -> None: ...

class JobRepository(Protocol): ...
class TranscriptRepository(Protocol):
    def bulk_insert_words(rows) -> None: ...   # single transaction
    def get_with_segments(id) -> Transcript: ...
class EdlRepository(Protocol): ...
class ArtifactRepository(Protocol): ...
```

- Modules depend on **protocols**, not on SQLAlchemy sessions (dependency inversion).
- Repositories own transaction boundaries; services never compose partial transactions across repositories.
- Row → domain mapping happens at the repository edge.

P2-05 adds forward-only migration `006_source_metadata`: nullable `sources.duration_ms`, `width`, `height`, `video_codec`, `fps` and `media_metadata` JSON, plus nullable/unique `inspection_job_id` FK to jobs. Existing upload/import rows and acquisition job associations remain unchanged; old sources start uninspected. The JSON holds versioned probe/hash/time provenance and all audio layouts/codecs/sample rates/channels. Queueing and duplicate-request admission are serialized with project deletion. Only the current running inspection owner with a live lease and no cancellation can persist validated metadata; source hash must match. Source rows are removed before all referenced jobs during confirmed metadata purge, with no disk deletion. Reinspection retains last successful facts, so readiness also requires the latest inspection status. FFprobe output is not stored as a media blob or written into sources.

## 6. Migrations

P2-06 adds forward-only `007_audio_artifacts`: nullable indexed `artifacts.cache_key` and nullable `metadata_json`. Existing rows are preserved with null values. Audio records contain a versioned profile, source/output hashes, duration and PCM properties. Repeated cache-hit jobs reference the original artifact through an `audio_ready` event rather than duplicating the row. The running-owner/lease/cancel/source/project checks, artifact insert, result event and numeric stage-2 checkpoint share one SQLite writer transaction. Existing artifact/job-event/source-before-job purge ordering remains unchanged; disk files are preserved.

- Alembic; **forward-only during the MVP.**
- Never run a migration while a worker holds a write transaction — startup coordinates (drain or check for active lease).
- Every migration ships with a matching test fixture.
- JSON schema changes to `edl_versions.document` require a `schema_version` bump plus a documented migration/compatibility rule.

## 7. IDs

Prefixed, sortable strings (ULID-style): `prj_…`, `src_…`, `tr_…`, `seg_…`, `w_…`, `hl_…`, `clip_…`, `job_…`, `exp_…`. Prefixing makes IDs self-describing in logs and error messages.

## 8. Backup and integrity

- `data/clipforge.db` + `-wal`/`-shm` form the backup unit; use SQLite's backup API or stop the worker before copying files.
- Startup: `PRAGMA integrity_check` + orphan-job reconciliation + artifact existence check.
- Corruption response is documented in [ERROR_HANDLING.md](ERROR_HANDLING.md) — **never silently delete the database.**

## 9. Acceptance criteria

- [ ] WAL enabled and verified at every connection.
- [ ] No media blob is stored in the database.
- [ ] Job claiming uses an atomic conditional UPDATE (tested).
- [ ] Bulk transcript inserts are transactional and complete for a large fixture.
- [ ] All foreign keys enforced; migration fixtures exist.
- [ ] Startup integrity check runs and reports.
- [ ] Repository protocols are the only persistence access path from services.

## 10. Future improvements

Partial indexes for hot job queries · table partitioning/archival for old `job_events` · full-text search over transcripts (FTS5) · DuckDB-based reporting on benchmarks.
