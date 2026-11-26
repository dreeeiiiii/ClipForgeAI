# ADR-001: Modular Monolith

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §6 |

## Context

ClipForge AI must serve one user on one machine with modest resources: AMD Ryzen 5 5500U, 7.3 GB usable RAM, no discrete GPU. It must deliver an end-to-end editing workflow while remaining maintainable by a single developer assisted by AI coding agents.

The system has genuinely different workloads — HTTP serving, long-running media processing, AI inference — which tempts a service-per-concern split. But each extra service costs RAM, startup time, configuration, and failure modes that this hardware cannot afford.

## Decision

We will build a **modular monolith**: one backend codebase organized into feature modules with explicit boundaries, plus **exactly one additional process** — the persistent background worker.

- Normal operation = FastAPI process (API + built static frontend) + worker process + Ollama service.
- Module boundaries are enforced by import rules, not by network hops.
- Layering follows lightweight clean architecture: `domain → ports ← adapters`, with a delivery layer on top and dependency injection at the composition root.
- Inter-module calls go through application interfaces or ports; reaching into another module's internals is forbidden.

## Consequences

### Positive
- Single deployment, no IPC, no service discovery, no container orchestration.
- Low process count keeps RAM headroom on a 7.3 GB machine.
- Modules can later be extracted if a real need appears, because boundaries already exist.
- Testable in-process with simple injection.

### Negative
- Boundaries are conventional, not physical — an agent can violate them without a compiler error.
- The worker and API share a schema; migration discipline is required.
- Scaling horizontally is not a goal and is explicitly not supported.

### Risks
- **Module erosion over time.** Mitigation: `REPOSITORY_STRUCTURE.md` ownership rules, import-lint rules, and review against ADR compliance sections.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Microservices (API / worker / ingest as services) | Multiple long-lived processes on 7.3 GB RAM; network serialization of large artifacts; deployment and debugging cost with no user benefit for a single local user |
| Single process (worker inside the API process) | Long FFmpeg/Whisper/Ollama operations would block or destabilize HTTP serving; memory spikes would take down the API; cancellation and restart semantics become coupled |
| Django / full-stack Python framework | Heavier default surface, less suited to a thin JSON API plus SSE with a separate React client |
| Separate repository per component | Fragmented docs, split versioning, no benefit for one developer |

## Compliance

- `backend/app/modules/*` must not import `backend/app/modules/<other>/*` internals.
- Only `backend/app/adapters/` may import FFmpeg/Whisper/Ollama clients.
- Exactly two Python entrypoints exist: `app/main.py` and `worker/runner.py`.
- No Docker/Redis/K8s configuration files exist in the repository.

## Related

[ADR-009](009-single-worker-concurrency.md) · [ADR-010](010-low-resource-sequential-processing.md) · [ARCHITECTURE.md](../ARCHITECTURE.md) · [REPOSITORY_STRUCTURE.md](../REPOSITORY_STRUCTURE.md)
