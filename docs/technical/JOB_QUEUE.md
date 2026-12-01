# Job Queue

`STATUS: APPROVED`

**Authority for:** job state machine, checkpointing, progress, cancellation, retries, recovery, and bounded admission.
Related: [ADR-004](../decisions/004-persistent-job-queue.md) · [ADR-009](../decisions/009-single-worker-concurrency.md) · [ADR-010](../decisions/010-low-resource-sequential-processing.md) · [API.md](API.md)

---

P1-04 implements state validation, bounded enqueue, atomic claim, leases and recovery in `SqliteJobStore` behind the `JobStore` port. Claims refuse while any active job exists, including waiting-memory jobs. Every mutation commits with an event. Recovery is a system-only validated exception from expired active states to queued, retaining `checkpoint_stage`; queued/preflight/checkpointing may cancel/fail to support safe lifecycle errors. P1-05 adds `python -m worker.runner` (run from backend), a Windows byte-range process lock, periodic heartbeat and signal-driven cooperative stop. Missing stage handlers fail explicitly; registered handlers must persist validated completion themselves. A returned handler cannot implicitly mark a job successful. P1-10 delivers committed events over SSE, reading short transactions in a background thread; the database remains authoritative. P1-14 adds confined scratch cleanup under the worker lock at startup/shutdown. Idle loops repeat orphan reconciliation so a lease expiring after startup is recovered without another restart. Pipeline stage execution remains unimplemented.

## 1. Purpose

P2-04 registers one concrete standalone handler: `ingest_youtube`. Submission persists acknowledged source input in `jobs.input_json`; normal bounded enqueue/atomic claim/heartbeat/recovery apply. The handler transitions preflight → running, launches one isolated acquisition child, and reports checkpointing → completed only after finding a validated published source. Completion here means source acquisition only. Failure/cancellation/timeout reap the child and remove its generated scratch file; existing sources survive. A lost/expired lease prevents child publication. A source associated with the job can be reused on recovery after its hash is rechecked. Queued cancellation is recorded for the worker to honor on claim; committed acquisition is not undone. Full pipeline stage handlers remain unimplemented.

Run long pipeline work durably in a dedicated Python worker, with real-time progress, cancellation, retry, and crash recovery — using SQLite as the coordination store and SSE as the delivery channel.

P2-05 registers `inspect_source` alongside standalone acquisition. Its durable input contains only a source ID; duplicate pending submissions reuse one job. The global worker claim serializes execution with other jobs. The handler runs bounded/cancellable FFprobe, persists validated facts under current ownership, then checkpoints/completes. Cancellation and inspection errors produce terminal states with registered codes and preserve source bytes. This job does not launch audio extraction, proxies or later pipeline stages.

## 2. State machine

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> preflight: worker claims job (atomic)
    preflight --> waiting_memory: insufficient RAM / disk
    waiting_memory --> preflight: backoff elapsed AND memory available
    waiting_memory --> cancelled: user cancels
    preflight --> running: heavy slot acquired
    running --> checkpointing: stage produced artifact
    checkpointing --> preflight: next stage
    checkpointing --> completed: all stages done
    running --> failed: stage error (retries exhausted)
    running --> cancelled: cancellation honored
    failed --> queued: user retries (from last checkpoint)
    cancelled --> queued: user re-runs (from last checkpoint)
    completed --> [*]
```

### Transition rules
- Every transition is written through a **single state-machine helper** — no ad-hoc status assignments in stage code.
- Transitions are validated against an allowed-transition table; illegal transitions raise and are logged.
- Each transition records `at`, `actor` (`worker|user|system`), and optional `reason`.

## 3. Data model (summary)

Full schema: [DATABASE.md](DATABASE.md).

| Table | Purpose |
| --- | --- |
| `jobs` | One pipeline run: type, status, priority, progress, current stage, error, worker lease |
| `stage_runs` | Per-stage record: status, attempts, started/ended, duration, metrics, error |
| `job_events` | Append-only event log (state changes, progress, warnings) for replay + audit |
| `artifacts` | Artifact registry: stage, path, hash, schema version, size |

**`jobs` key fields:** `id`, `project_id`, `type`, `status`, `priority`, `stage_index`, `progress_pct`, `checkpoint_stage`, `worker_id`, `lease_expires_at`, `cancel_requested`, `error_code`, `error_message`, `created_at`, `updated_at`, `attempts`.

## 4. Claiming and leases

```sql
-- Single-writer discipline, atomic claim
UPDATE jobs
   SET status = 'preflight', worker_id = :w, lease_expires_at = :now + :ttl
 WHERE id = (
   SELECT id FROM jobs
    WHERE status = 'queued'
    ORDER BY priority DESC, created_at ASC
    LIMIT 1
 )
RETURNING *;
```

- **Lease / heartbeat:** the worker refreshes `lease_expires_at` periodically. A job whose lease expires while `running` is considered orphaned.
- **Startup reconciliation:** before claiming anything, the worker finds `preflight|running|checkpointing` jobs with expired leases and resets them to their last `checkpoint_stage`, marking an `orphan_recovered` event.

## 5. Checkpointing

- A checkpoint = **stage artifact written + `stage_runs` row committed + `jobs.checkpoint_stage` advanced**, atomically.
- Recovery resumes at `checkpoint_stage + 1`.
- Artifacts are content-hashed; a resumed stage verifies its input hashes still match before skipping.
- This is what makes acceptance criterion 12 possible: **a failure never restarts the entire pipeline.**

## 6. Progress reporting

- Coarse: `stage_index / 16` as a percentage.
- Fine: stage-local progress (FFmpeg `-progress`, transcription segment index, analysis chunk index).
- Write-then-persist-then-push: DB is the source of truth; SSE subscribers receive `job_progress` events; a reconnecting client replays from DB.

Event payload:

```jsonc
{
  "type": "job_progress",
  "job_id": "job_01H...",
  "stage_index": 8, "stage_total": 16,
  "stage": "analyze_chunks",
  "pct": 52.5,
  "step": 12, "steps": 34,
  "message": "Analyzing chunk 12 of 34",
  "at": "2026-11-26T12:03:11Z"
}
```

## 7. Cancellation

1. User issues cancel → `cancel_requested = 1` (persisted immediately).
2. Worker observes it at stage boundaries and at FFmpeg progress callbacks.
3. Children are terminated (graceful → forced), partials cleaned.
4. Status → `cancelled`, with a `job_event` for audit.
5. Re-running a cancelled job resumes from the last checkpoint.

Cancellation must feel responsive during long stages — bounded by the stage's progress callback interval.

## 8. Retries and error policy

| Error class | Retry? | Strategy |
| --- | --- | --- |
| Transient (DB busy, Ollama briefly unreachable) | Yes | Exponential backoff, bounded |
| Validation (AI schema) | ≤ 2 | Re-prompt with error → degrade |
| Resource refusal (`waiting_memory`) | Yes | Backoff + re-measure; not a failure |
| Child OOM | Once | Retry with **lower thread cap** + reduced settings |
| Capability (missing model/libass) | No | Hard fail with actionable message |
| Bug / unexpected exception | No | Fail stage, keep logs, surface stack to diagnostics |

Each `stage_run` records `attempts`; retries create new rows rather than overwriting history.

## 9. Bounded admission

- `MAX_QUEUED_JOBS` (configurable) — over-limit submissions return a clear rejection.
- Only **one heavy job** executes globally (ADR 009/010).
- Heavy vs light stage classification per [PROCESSING_PIPELINE §3](PROCESSING_PIPELINE.md).

## 10. Worker lifecycle

```
startup → read config → reconcile orphans → open DB (WAL) →
register stage handlers → health/heartbeat loop →
claim → preflight(memory/disk/capability) → run stages with checkpoints →
finalize → wait for next job → shutdown (finish/cancel current, cleanup tmp)
```

- Graceful shutdown on SIGINT/SIGTERM: finish or checkpoint the current stage, release model, clean temp files.
- Crash safety comes from WAL + reconciliation, not from graceful shutdown alone.

## 11. Failure scenarios

| Scenario | Handling |
| --- | --- |
| Worker killed mid-stage | Lease expires → next startup resets to last checkpoint |
| Browser refresh during job | Nothing changes server-side; SSE reconnect replays state from DB |
| Two workers started accidentally | Lease + single-writer discipline; second worker refuses to claim (guarded); documented as unsupported |
| Queue overflow | Rejected at admission with a clear message |
| SQLite busy | `busy_timeout` + bounded retry in repository layer |
| Stage artifact missing after claimed success | Hash check fails → re-run that stage only |
| Ollama unloaded unexpectedly | AI stage fails retryably with a clear message |

## 12. Acceptance criteria

- [ ] Kill the worker mid-pipeline; restart resumes from the last checkpoint.
- [ ] Refreshing the browser during processing preserves and restores progress display.
- [ ] Cancel during a long render leaves no partial file presented as complete, status `cancelled`.
- [ ] Two heavy stages never run concurrently (ADR-009 compliance test).
- [ ] A `waiting_memory` job proceeds automatically once memory frees, with no user data loss.
- [ ] Every state transition is recorded in `job_events`.
- [ ] Queue rejects over-limit jobs with an explicit message.

## 13. Future improvements

Priority preemption between stages · multiple *light* job workers · per-stage timing telemetry dashboard · dead-letter view for failed jobs · batch re-run controls.
