# ADR-004: Persistent SQLite-Backed Job Queue

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §6, §8 |

## Context

Pipeline stages (transcription, AI analysis, rendering) take minutes to hours. Requirements: work must survive browser refreshes and process restarts, report progress in real time, and support cancellation, retry, and checkpoint recovery.

An in-memory queue loses everything on restart. A dedicated broker (Redis, RabbitMQ, Celery) adds a resident service and RAM cost the hardware cannot justify.

## Decision

Implement the job queue as **SQLite tables plus a dedicated Python worker process**.

- Jobs and stage runs are rows; state transitions follow an explicit state machine (see [JOB_QUEUE.md](../technical/JOB_QUEUE.md)).
- The worker claims work with an **atomic conditional update** (`UPDATE jobs SET status='running', worker_id=? WHERE status='queued'` ordered by priority, created_at).
- Progress, stage, percentage, and last error are persisted rows — the database is the source of truth; SSE is a *projection* of it.
- Checkpoints are written **per stage** so a restart resumes from the last completed stage, not from zero.
- Cancellation is a persisted flag the worker polls; it is honored between stages and at FFmpeg progress callbacks.
- The queue is **bounded**: only one heavy job runs at any time, and a configurable cap limits queued jobs.

## Consequences

### Positive
- Durability and auditability for free — job history is queryable.
- No extra service, no extra RAM, no broker to install or break.
- Progress survives refresh: reconnecting SSE replays current state from the DB.
- Recovery logic has a single place to live.

### Negative
- Throughput is intentionally capped at one heavy stage — longer wall-clock time (accepted, see ADR 010).
- SQLite is a coordination mechanism, not a distributed queue; the design does not support multiple workers.
- Polling-based cancellation adds latency (bounded, documented).

### Risks
- **Stuck `running` rows after a crash.** Mitigation: startup reconciliation resets orphaned jobs to their last checkpoint, with a heartbeat/lease column.
- **Busy database during long renders.** Mitigation: progress writes are small, frequent-but-cheap, and read paths never run inside a write transaction.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| In-memory queue | Lost on crash/restart; contradicts durability requirement |
| Celery + Redis broker | Two extra resident processes and significant RAM; heavy dependency footprint for one worker |
| APScheduler / RQ | Extra dependency and daemon semantics without durability gains over a table |
| Frontend-driven polling | No durability, no recovery, and progress dies with the browser tab |

## Compliance

- Job state transitions only occur through the state-machine helper — no ad-hoc `status = '…'` assignments in stage code.
- Every stage writes a checkpoint artifact and a `stage_runs` row before reporting success.
- Worker startup performs orphan reconciliation before claiming work.

## Related

[ADR-009](009-single-worker-concurrency.md) · [ADR-010](010-low-resource-sequential-processing.md) · [technical/JOB_QUEUE.md](../technical/JOB_QUEUE.md) · [technical/API.md](../technical/API.md)
