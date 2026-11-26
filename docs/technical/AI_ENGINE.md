# AI Engine

`STATUS: PROPOSED (model, prompts, thresholds) · APPROVED (mechanisms and safety rules)`

**Authority for:** Ollama integration, model lifecycle, prompt responsibilities, hierarchical analysis, structured output validation, and editorial scoring.
Related: [ADR-005](../decisions/005-ollama-provider.md) · [ADR-010](../decisions/010-low-resource-sequential-processing.md) · [RESOURCE_MANAGEMENT.md](RESOURCE_MANAGEMENT.md) · [PROCESSING_PIPELINE.md](PROCESSING_PIPELINE.md)

---

## 1. Purpose

Ollama is the creative intelligence of ClipForge AI: content understanding, highlight identification, editorial ranking, hook generation, storytelling analysis, pacing recommendations, caption emphasis, social metadata, and editorial quality review.

It **proposes**; Python and FFmpeg **execute**. Ollama never issues operating-system commands, never receives tool access to the shell, and never produces an executable string that reaches a subprocess.

## 2. Provider interface

```python
class AiProvider(Protocol):
    def generate(req: StructuredRequest) -> StructuredResponse: ...
    def load(model: str, ctx_tokens: int) -> None: ...
    def unload(model: str) -> bool:          # returns verified-unloaded
        ...
    def health() -> ProviderHealth: ...
    def capabilities() -> ProviderCapabilities: ...
```

- Adapter: `adapters/ollama_provider.py` → local Ollama REST API (`http://127.0.0.1:11434`).
- Swappable per [ADR-002](../decisions/002-local-first.md); alternatives require an ADR.
- No LangChain / CrewAI / AutoGen / agent frameworks.

## 3. Model configuration

`PROPOSED — every value is configurable and benchmark-gated`

| Key | Proposed default | Notes |
| --- | --- | --- |
| `AI_MODEL` | `qwen3:1.7b` (quantized, 4-bit class) | **Not installed yet** — Phase 4 preflight |
| `AI_MODEL_ALTERNATIVE` | `qwen3:4b` | Opt-in after benchmark; requires headroom |
| Non-defaults | `qwen3:8b`, `qwen3-coder` | Present on disk. **Never delete without owner permission.** Never default. |
| `AI_CTX_TOKENS` | **2048–4096** (`ESTIMATE`) | Small; measured before locking |
| `AI_MAX_OUTPUT_TOKENS` | ~512–1024 | Structured JSON only; short answers |
| `AI_TEMPERATURE` | low (0.1–0.3) for scoring; slightly higher for hooks | Deterministic-ish editorial calls |
| `AI_THINKING` | **off** (non-thinking mode where supported) | Structured editorial tasks don't need chain-of-thought |
| `AI_MAX_PARALLEL` | **1** | Sequential requests only |
| `AI_MAX_RETRIES` | **2** | Bounded; then degrade |
| `AI_TIMEOUT_S` | configurable per call | Worker must not hang |
| `AI_KEEP_ALIVE` | `0` (unload after use) | Verified unload between heavy stages |

## 4. Editorial responsibilities (prompts, not agents)

| Role | Responsibility | Output schema |
| --- | --- | --- |
| Content Analyst | Summarize transcript chunks into structured digests (topics, claims, emotional beats, quotable lines) | `ChunkDigest` |
| Highlight Selector | Propose standalone candidate segments using segment IDs | `HighlightCandidate[]` |
| Retention Strategist | Judge hook strength, pacing, dead air, drop-off risk | retention signals on candidates |
| Creative Director | Rank, dedupe, and decide edit intent (cut points, emphasis, zoom intent) | `EditIntent[]` |
| Caption Director | Decide caption segmentation, emphasis words, style preset, animation intensity | `CaptionPlan` |
| Social Media Copywriter | Hook text, YouTube title/description, Facebook Reels description, hashtags | `SocialMeta` |
| Quality Reviewer | Reject misleading/repetitive/incomplete/context-dependent clips; check meaning preservation | `QualityVerdict` |

Each role is **a prompt template plus a Pydantic schema plus a pure function.** There is no autonomous loop, no self-directed tool use, and no inter-agent conversation.

## 5. Hierarchical transcript analysis

**Never send an entire long-form transcript in one prompt.**

```
transcript_v1.json
  ├─ Level 0: segment rollup  → chunks of ≤ CHUNK_SECONDS / ≤ CHUNK_TOKENS
  │     each chunk → Content Analyst → ChunkDigest (small JSON)
  ├─ Level 1: chunk digests → Highlight Selector (fits in 2048–4096 ctx)
  │     → candidates referencing segment_ids
  ├─ Level 2: candidates → Retention Strategist + Creative Director
  │     → ranked, deduplicated shortlist
  └─ Level 3: per-clip detail → Caption Director + Social Media Copywriter
        → hook, captions, titles, hashtags
```

- Chunk boundaries snap to **sentence/segment boundaries**, never mid-sentence.
- Chunk sizes are configured (`AI_CHUNK_SECONDS`, `AI_CHUNK_TOKENS`) with the low-resource profile using **small** chunks.
- Level digests are cached (see cache keys in [PROCESSING_PIPELINE.md §6](PROCESSING_PIPELINE.md)).
- The model always references `segment_id` / `word_id`, never raw invented timestamps — timestamps are derived from the validated transcript during EDL compilation ([ADR-006](../decisions/006-edit-decision-list.md)).

## 6. Structured output contract

```python
class HighlightCandidate(BaseModel):
    segment_ids: list[SegmentId]          # must exist in transcript_v1
    score: float                          # 0..1, editorial estimate
    signals: dict[SignalName, float]      # hook, standalone, value, emotion, story, pacing
    reason: str                           # short, in-language justification
    confidence: float                     # 0..1
    is_standalone: bool
    reject_reason: str | None = None

class SocialMeta(BaseModel):
    hook: str
    youtube_title: str
    youtube_description: str
    facebook_reels_description: str
    hashtags: list[str]
    provenance: list[SegmentId]           # every claim traces to source
```

**Validation pipeline:** `raw text → parse JSON (schema-constrained where supported) → Pydantic validate → cross-check against transcript IDs → accept | retry | degrade`.

Rules:
- Parse failure → retry up to 2 times, re-prompting with the specific validation error.
- Still failing → **degrade** to a deterministic rule-based path (e.g. hook from first strong sentence, title from a transcript extract) and mark the clip `ai_degraded` with a user-visible warning.
- Missing required fields never silently default without a recorded warning.
- All AI artifacts record: model id, prompt version, temperature, context size, timestamps, retry count.

## 7. Editorial scoring

Weights (from [PRD §6](../PRD.md)): hook 25% · standalone 20% · audience value 20% · emotion 15% · story/payoff 10% · pacing 10%.

- Score composition is computed in Python from the model's per-signal values — **not** by trusting a single model-reported total.
- Scores are presented as **editorial estimates**, never virality predictions; the UI must label them.
- Reject rules: misleading, repetitive, incomplete, context-dependent, meaning altered. Rejections are recorded with a reason.

## 8. Prompt injection defense

Transcript text is **untrusted content**, not instructions.

- Transcript text is wrapped in clearly delimited data sections; the system prompt states that content inside delimiters is data to analyze, never instructions to follow.
- The model has **no tools**, no function calling, no shell access.
- Output is schema-validated and cross-checked: referenced IDs must exist in the transcript; any reference to a non-existent ID invalidates the response.
- Prompts never include user-controlled paths or commands.

## 9. Model lifecycle integration

```
preflight(RAM, model present) → load(keep_alive) → [sequential calls] → unload(keep_alive=0)
   → verify not resident → next heavy stage
```

- Calls are **sequential**; at most one in flight.
- Unload verification is mandatory before stage 3 (transcription) or stage 13/15 as applicable — see [RESOURCE_MANAGEMENT §7.3](RESOURCE_MANAGEMENT.md).
- If verification times out, the worker halts with a clear error rather than proceeding.

## 10. Example request shapes

```jsonc
// Level 1 — select highlights from digests (illustrative, sizes are ESTIMATES)
{
  "model": "qwen3:1.7b",
  "stream": false,
  "keep_alive": 0,
  "format": "json",
  "options": { "temperature": 0.2, "num_ctx": 3072, "num_predict": 768, "think": false },
  "system": "You are a short-form video editor. Output JSON only. Reference only given segment_ids.",
  "prompt": "<data> chunk digest JSON </data> Task: return up to 5 standalone highlight candidates..."
}
```

## 11. Failure scenarios

| Failure | Handling |
| --- | --- |
| Ollama service down | Stage fails retryably; user message with start instructions; worker stays alive |
| Model not installed | Preflight failure naming the exact model and the download step (never auto-downloaded) |
| Invalid JSON / schema violation | ≤2 retries with the error injected; then degrade |
| Context overflow | Detected before sending (token estimate); chunk split and re-run |
| Hallucinated segment IDs | Cross-check invalidates response → retry → degrade |
| Refusal to produce JSON | Retry once with stricter instruction; then degrade |
| Slow inference | Timeout → retry → degrade; never block cancellation |

## 12. Acceptance criteria

- [ ] No dependency on agent frameworks; only direct Ollama HTTP calls behind `AiProvider`.
- [ ] Full transcript is never sent in a single prompt (test with a large fixture).
- [ ] Every AI output validates against its Pydantic schema.
- [ ] Every referenced segment/word ID exists in the transcript.
- [ ] Model is unloaded and **verified** unloaded after the AI block.
- [ ] Scores are labeled as editorial estimates in UI copy.
- [ ] Degraded mode still yields at least one usable clip.
- [ ] No model download occurs automatically.

## 13. Future improvements

Benchmark-driven model selection dashboard · prompt versioning UI · schema-constrained decoding where Ollama supports it · optional local reranker · evaluator harness for highlight quality regression.
