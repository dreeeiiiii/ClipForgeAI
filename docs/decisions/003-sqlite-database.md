# ADR-003: SQLite with WAL Mode

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §7 |

## Context

All project state must survive restarts: projects, jobs, transcripts, clips, EDL versions, artifacts, and progress events. The deployment target is a single Windows machine with no infrastructure and no DBA.

The main risk with SQLite is multi-process access: both the API and the worker touch the database concurrently, and heavy media work must never block reads.

## Decision

Use **SQLite in WAL journal mode** as the single system of record, accessed through SQLAlchemy 2.x with Alembic migrations.

- WAL enabled at every connection (`PRAGMA journal_mode=WAL`), plus `synchronous=NORMAL`, `foreign_keys=ON`, `busy_timeout`.
- **Single-writer discipline:** the background worker owns long write transactions; API writes are short and immediate.
- Blob payloads (media) are **never** stored in the database — only file paths and metadata (see [STORAGE.md](../technical/STORAGE.md)).
- Migrations are forward-only during the MVP and are never run while a worker holds a write transaction.

## Consequences

### Positive
- Zero operational overhead; one file to back up alongside the `data/` directory.
- Readers are not blocked by writers, so the gallery and progress UI stay responsive during processing.
- Native Windows support; no service to install.
- ACID semantics make job-state transitions and checkpoints trustworthy.

### Negative
- No horizontal scaling (irrelevant for the MVP).
- Cross-process writes require `busy_timeout` handling and careful transaction scoping.
- Concurrent schema migration needs coordination with a running worker.
- WAL files (`-wal`, `-shm`) must be handled correctly during backup/copy.

### Risks
- **Write contention between API and worker.** Mitigation: worker as primary writer, short API transactions, `busy_timeout`, and retry-on-`SQLITE_BUSY` in the repository layer.
- **Corruption from an interrupted write.** Mitigation: WAL, `synchronous=NORMAL`, integrity check at startup, and documented backup procedure.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| PostgreSQL | Requires a resident service — unacceptable RAM and setup cost on 7.3 GB |
| JSON/YAML files as the store | No transactions, no concurrent-safe job claiming, high corruption risk |
| DuckDB | Analytical orientation; weaker fit for transactional job state |
| Redis as primary state | Explicitly excluded by the project brief; volatile by default |

## Compliance

- Every connection sets WAL and `busy_timeout`.
- `grep -r "sqlite3.connect"` outside the SQLAlchemy layer is a violation.
- No table stores binary media; file paths only.
- Job claiming uses an atomic conditional `UPDATE`, never read-then-write.

## Related

[ADR-004](004-persistent-job-queue.md) · [technical/DATABASE.md](../technical/DATABASE.md) · [technical/STORAGE.md](../technical/STORAGE.md)
