# ADR-009: Single Worker Concurrency

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §6, §8 |

## Context

The project brief requires starting with one heavy-processing job at a time and explicitly excludes parallel processing from the MVP. The machine has 6 physical cores, 7.3 GB RAM, and no GPU: running two heavy stages simultaneously would compete for both memory and CPU, produce unpredictable latency, and risk OS-level OOM termination.

## Decision

Exactly **one worker process** exists, and it executes **one heavy processing stage at a time**, globally.

- A single heavy-stage slot is guarded by an in-worker lock plus a persisted `running` job row — not merely a semaphore.
- Multiple *jobs* may be queued; they are executed strictly one at a time, ordered by priority then creation time.
- The queue itself is **bounded** by a configurable maximum; submissions beyond it are rejected with a clear message rather than silently accumulating disk and RAM pressure.
- Light tasks (health checks, progress reads, small metadata writes) may run concurrently and are explicitly classified as `light`.
- Anything that spawns FFmpeg, Whisper, or an Ollama generation is `heavy`.
- CPU thread counts for heavy stages come from the active hardware profile and the live memory gate.

## Consequences

### Positive
- Predictable, provable memory ceiling — the core survival requirement on 7.3 GB.
- Simple, debuggable job semantics; no distributed-lock complexity.
- Fair CPU allocation to the interactive UI because only one stage competes with it.
- Cancellation and checkpointing are tractable: exactly one stage to interrupt.

### Negative
- Wall-clock time for a multi-clip project is materially longer than on a parallel design.
- No throughput gain from the 12 logical threads across stages — only within a single stage's FFmpeg/Whisper settings.
- A long render delays all queued work; there is no priority preemption in the MVP.

### Risks
- **Perceived slowness.** Mitigation: honest stage-level progress, preview proxies for fast iteration, and an explicit statement of expected timing once benchmarks exist.
- **Stage-level regressions silently reintroducing parallelism.** Mitigation: the heavy-slot guard is a single choke point and is covered by a test asserting that two heavy stages never overlap.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Thread pool with N heavy jobs | Threads share one process memory space; Python GIL plus native libs make reclamation unreliable; violates one-stage requirement |
| Multiple worker processes | Multiplies peak RAM; SQLite single-writer contention worsens |
| Async concurrency inside one worker | Native FFmpeg/Whisper/Ollama calls release the GIL unpredictably — true parallelism without memory isolation |
| Priority preemption mid-stage | Complex checkpoint semantics; unnecessary for a single-user workflow |

## Compliance

- A single `HeavySlot` guard exists in `worker/scheduler.py`; acquiring it is mandatory for `heavy` stages.
- A test asserts that no two `heavy` stages run concurrently for the same or different jobs.
- `pipeline` stage metadata declares `heavy` or `light` classification for every stage.

## Related

[ADR-010](010-low-resource-sequential-processing.md) · [ADR-004](004-persistent-job-queue.md) · [technical/RESOURCE_MANAGEMENT.md](../technical/RESOURCE_MANAGEMENT.md) · [technical/JOB_QUEUE.md](../technical/JOB_QUEUE.md)
