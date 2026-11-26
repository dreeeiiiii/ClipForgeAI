# Testing Strategy

`STATUS: APPROVED`

**Hardware-aware:** tests must be fast and low-memory on a 7.3 GB machine with no GPU. No test may require a GPU, network AI, or a two-hour video.

---

P1-13 provides `.\scripts\check.ps1` as the local gate runner. Default pytest excludes the benchmark marker; run `pytest -m benchmark` explicitly for future opt-in measurements. Frontend tests use a single worker. Generated boundary contracts are checked against Pydantic. Two automated foundation E2E flows run through `npm run test:e2e` (included in check.ps1), using installed Edge, one worker and an isolated API workspace. Browser/model downloads are not part of setup. Separate production browser screenshots were also inspected at phase exit.

## 1. Test tiers

| Tier | Tool | Scope | Runtime target |
| --- | --- | --- | --- |
| **T0 Static** | Ruff, mypy, ESLint, Prettier, `tsc --noEmit` | Lint, types, style | seconds |
| **T1 Unit** | Pytest, Vitest | Pure domain logic, validators, rules | seconds |
| **T2 Integration** | Pytest | Repos, stage contracts, adapters with real SQLite + tiny files | < 1 min |
| **T3 Contract** | Pytest | API DTOs, SSE events, error envelope, **EDL schema** | < 1 min |
| **T4 End-to-end** | Playwright | Browser flows against a seeded app | a few minutes |
| **T5 Performance/benchmark** | Pytest (opt-in marker) | Memory, render time, transcription speed — the B1–B13 list | manual/opt-in |

**Default run = T0–T4.** T5 is opt-in (`pytest -m benchmark`) and **never** a merge gate, because it's hardware- and time-dependent.

## 2. Fixtures (small and fast)

| Fixture | Purpose |
| --- | --- |
| `tiny_10s.mp4` | 10-second horizontal clip, 640×360 — full pipeline smoke test |
| `tiny_60s.mp4` | 60-second clip for a realistic end-to-end path |
| `tiny_audio.wav` | Pre-extracted audio for transcription tests |
| `transcript_small.json` | Valid word-level transcript with `segment_id`/`word_id` |
| `transcript_large.json` | Generated large transcript for chunking tests (text only) |
| `edl_valid.json` / `edl_invalid_*.json` | Schema + rule fixtures (one per V1–V16 failure) |
| `ai_valid.json` / `ai_malformed.json` / `ai_hallucinated_ids.json` | AI validation + degradation paths |
| `hostile_transcript.json` | Prompt-injection attempts |
| `path_traversal_cases` | `../`, absolute, UNC, symlink escape |
| `ssrf_urls` | loopback, RFC1918, link-local, redirect chains |

**Rule:** never commit copyrighted media. Generate tiny clips with FFmpeg in a fixture factory, or use owner-provided short samples.

## 3. What must be tested (high-signal list)

### Domain / EDL
- All 16 validation rules: one passing + failing fixture each.
- Version creation, parent linkage, rollback semantics.
- Determinism: same EDL + profile → equivalent output.

### Pipeline
- Stage contracts: each stage validates inputs, writes artifacts, cleans partials on cancel.
- Cache keys: caption-only edit re-runs stages 14–16 only.
- Resumption: interrupt at stage N → restart continues at N+1.
- **Whisper and Ollama never co-resident** (lifecycle test).
- **Two heavy stages never overlap** (ADR-009 compliance test).

### Resource management
- Preflight refuses when headroom < reserve + need; produces `waiting_memory` with a message.
- Thread caps leave ≥2 logical threads free.
- Disk-floor refusal.
- Cleanup never touches `sources/`.

### AI
- Malformed JSON → bounded retries → degraded result, still usable.
- Hallucinated segment IDs rejected.
- Full-transcript prompt is never constructed (assert on request size/chunking).
- Prompt-injection fixture cannot change output schema.

### Security
- SSRF, traversal, oversized upload, `Host`/`Origin` rejection, FFmpeg arg smuggling, ASS code injection.

### API / SSE
- Error envelope shape for every class.
- Reconnect + replay of current job state.
- Optimistic-concurrency conflict on EDL writes.

### Frontend
- Unit: components, store slices, hooks with mocked API.
- E2E: create project → simulated processing → clips → edit caption → export (mocked slow stages in E2E to keep it fast).

## 4. Hardware-aware practices

- **Memory:** optional assertions that peak RSS stays under a test-profile budget (marked, non-blocking until benchmarked).
- **CPU:** cap threads in tests (`FFMPEG_THREADS=2`) so CI/dev stays interactive.
- **No GPU dependency** anywhere in T0–T4.
- **Time:** long-running work is mocked or replaced by seeded intermediate artifacts — tests never transcribe a long file.
- **Isolation:** each test uses a temp `data/` root; parallel-safe (pytest-xdist with per-test dirs).

## 5. Test organization

```
backend/tests/
├── unit/            # domain, rules, validators
├── integration/     # repos, stages, adapters
├── contract/        # api, sse, edl schema
├── security/        # ssrf, traversal, injection
├── fixtures/        # media + json fixtures
└── benchmark/       # opt-in B1–B13

frontend/src/
├── **/*.test.ts(x)  # vitest, colocated
└── e2e/             # playwright specs
```

## 6. Coverage expectations

- Domain and EDL validation: **near-complete** (these protect the render).
- Adapters/stages: happy path + primary failure + cleanup.
- UI: critical paths (progress, edit, export) + empty/error states.
- Coverage % is a signal, not a goal — meaningful assertions matter more than the number.

## 7. Reporting rules

- **Never claim a test passed without running it.** (AGENTS.md standing rule.)
- Record the actual command and outcome in the task status.
- Benchmark results are `ESTIMATE`-free only when a real measurement exists — store the number, the hardware, and the date.

## 8. Acceptance criteria

- [ ] `pytest`, `npm run lint`, `npm run typecheck`, `npm test` all pass from a clean checkout.
- [ ] E2E covers the vertical slice path with mocked slow stages.
- [ ] Security test list in §3 exists and passes.
- [ ] No test requires a GPU or network AI.
- [ ] Benchmark tier is opt-in and excluded from the default run.

## 9. Future improvements

Golden-file render comparisons · property-based tests for EDL invariants · automated memory profiling in T5 · visual regression for caption styles.
