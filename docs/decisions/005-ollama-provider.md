# ADR-005: Ollama as the AI Provider

| Field | Value |
| --- | --- |
| **Status** | `APPROVED` |
| **Date** | 2026-11-26 |
| **Deciders** | Project owner |
| **Consulted** | Project brief §10, [TECH_STACK.md](../TECH_STACK.md) |

## Context

Ollama must act as the creative intelligence — content understanding, highlight selection, storytelling, caption emphasis, and social copywriting — while never executing operating-system commands.

The machine has 7.3 GB usable RAM, so the runtime must support on-demand loading, explicit unloading, and small quantized models. Frameworks such as LangChain, CrewAI, or AutoGen add abstraction layers that obscure prompt handling, inflate dependencies, and in some cases encourage agentic tool-calling patterns that are explicitly out of scope.

## Decision

**Direct integration with the local Ollama REST API**, wrapped behind an `AiProvider` port.

- **Initial model:** Qwen3 1.7B, quantized (4-bit class). `PROPOSED` pending benchmark.
- **Optional model:** Qwen3 4B after benchmarking. All model selection configurable.
- **Non-defaults:** installed `qwen3:8b` and `qwen3-coder` are *not* defaults. They must never be deleted without explicit owner permission.
- Structured JSON output validated by Pydantic schemas; invalid output triggers bounded retry (default 2) then graceful degradation.
- **Hierarchical transcript analysis:** long transcripts are chunked and summarized into small structured digests; the full transcript is **never** sent in one prompt.
- Proposed context window **2048–4096 tokens** (`ESTIMATE`, subject to testing).
- Sequential AI requests — one in flight.
- Non-thinking mode where supported, for structured editorial tasks.
- Explicit model unload after AI processing via `keep_alive=0` (and/or `DELETE /api/generate` lifecycle controls), **with verification that the model actually left memory** before the next heavy stage starts.
- Transcript text is treated as **untrusted data**, never as instructions (prompt-injection defense).

**No agent frameworks.** The seven editorial roles (Content Analyst, Highlight Selector, Retention Strategist, Creative Director, Caption Director, Social Media Copywriter, Quality Reviewer) are specialized prompts and functions — not autonomous agents, not tool-calling loops.

## Consequences

### Positive
- Zero per-call cost; local, private, offline after setup.
- `AiProvider` port keeps the runtime swappable without touching use cases.
- Tight prompts plus small context keep latency and RAM within reach of this CPU.
- Deterministic Pydantic validation prevents malformed model output from reaching the renderer.

### Negative
- Editorial judgment is bounded by a 1.7B-class model — noticeably weaker than hosted frontier models.
- Hierarchical chunking adds stages and wall-clock time.
- Unload/reload between stages costs seconds, but is necessary for memory safety.

### Risks
- **Structured output reliability at small model sizes.** Mitigation: schema-constrained decoding where available, strict Pydantic validation, bounded retries, and fallback to a rule-based highlight selector so the pipeline still completes.
- **Model choice must be re-validated after any hardware change.** Mitigation: benchmark gates in [ROADMAP.md](../ROADMAP.md) and a benchmark task list in [TASKS.md](../TASKS.md).

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| LangChain / LlamaIndex | Abstraction cost and prompt indirection with no benefit for direct REST calls; expands dependency surface on a low-RAM machine |
| CrewAI / AutoGen / multi-agent | Explicitly excluded by scope; autonomous agents invite tool-calling that could reach the OS |
| Hosted LLM APIs | Violates local-first (ADR 002) and adds recurring cost — the problem this project exists to solve |
| llama.cpp server / LM Studio | Viable, but Ollama is simpler to install and operate; the `AiProvider` port preserves the option for later |
| Qwen3 8B as default | Insufficient headroom alongside OS, FFmpeg, and captions on 7.3 GB RAM |

## Compliance

- No dependency on `langchain*`, `crewai`, `autogen`, `agent` frameworks in `requirements.txt`.
- Every Ollama call passes through `adapters/ollama_provider.py`.
- Every model response passes a Pydantic schema before use; failures increment a retry counter with a hard cap.
- After AI stages, the worker issues an unload and records verification before proceeding.

## Related

[ADR-002](002-local-first.md) · [ADR-010](010-low-resource-sequential-processing.md) · [technical/AI_ENGINE.md](../technical/AI_ENGINE.md) · [technical/RESOURCE_MANAGEMENT.md](../technical/RESOURCE_MANAGEMENT.md)
