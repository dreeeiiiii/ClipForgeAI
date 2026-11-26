# ADR-002: Local-First Operation

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §8, [PROJECT_VISION.md](../PROJECT_VISION.md) |

## Context

Commercial AI clip tools charge subscriptions, cap volume, and sell AI credits. They also upload content to third-party clouds. The project exists to remove both the recurring cost and the privacy tradeoff.

Conversely, fully offline operation is impossible at the edges: dependencies must be installed, models must be downloaded once, and authorized YouTube import requires network access.

## Decision

**All AI inference, transcription, video editing, and media storage run locally.** There is no mandatory paid API, no cloud AI dependency, and no telemetry that carries content.

Network access is permitted only for:
1. Installing dependencies,
2. Downloading AI models (one-time, user-initiated),
3. Importing a source the user is authorized to use,
4. Fetching documentation during development.

Ollama is the sole AI runtime in the MVP. Any future provider must be introduced behind the `AiProvider` port with an ADR.

## Consequences

### Positive
- Zero marginal cost per clip; the workflow never blocks on billing.
- Source media and transcripts never leave the machine.
- Fully functional without an internet connection after setup.

### Negative
- Model quality is bounded by what fits in 7.3 GB of RAM alongside the OS.
- No elastic compute: rendering speed is capped by a 15 W laptop CPU.
- Dependency/model installation still requires network access, so "no internet" cannot mean "no setup".

### Risks
- **Local model quality underperforms hosted models** for subtle editorial judgment. Mitigation: conservative scoring, human review in the loop, and re-benchmarking as hardware improves.
- **User expectation mismatch** if the interface implies cloud-class speed. Mitigation: honest progress reporting and honest score labeling (PRD §6).

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Cloud LLM APIs (OpenAI/Anthropic/etc.) | Recurring cost, mandatory account, content leaves the machine — contradicts the reason the project exists |
| Hybrid "local default, cloud optional" | Invites accidental dependency creep and a second untested code path during the MVP; can be revisited post-MVP with an ADR |
| Hosted Whisper APIs | Same privacy and cost objections; also removes offline capability |

## Compliance

- No API keys, tokens, or billing configuration in `.env.example`.
- No outbound HTTP client in `backend/app/adapters/` other than: Ollama (localhost), yt-dlp (user-initiated import), and package installation scripts.
- Security review in [SECURITY.md](../technical/SECURITY.md) must fail the build if a non-loopback AI endpoint appears without an ADR.

## Related

[ADR-005](005-ollama-provider.md) · [ADR-010](010-low-resource-sequential-processing.md) · [PROJECT_GOALS.md](../PROJECT_GOALS.md) · [technical/SECURITY.md](../technical/SECURITY.md)
