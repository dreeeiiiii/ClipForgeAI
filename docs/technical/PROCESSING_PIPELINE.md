# Processing Pipeline

`STATUS: APPROVED (stage order and contracts)`

**Authority for:** stage definitions, per-stage input/output contracts, dependencies, validation, failure behavior, caching, and artifact naming.
Related: [ADR-010](../decisions/010-low-resource-sequential-processing.md) · [ADR-004](../decisions/004-persistent-job-queue.md) · [RESOURCE_MANAGEMENT.md](RESOURCE_MANAGEMENT.md) · [JOB_QUEUE.md](JOB_QUEUE.md)

---

## 1. Purpose

A modular, sequential pipeline that transforms a source video into exported vertical clips. Every stage is independently restartable, cached, and produces disk-based artifacts — so changing captions or effects never re-triggers transcription.

## 2. Stage overview (16 approved steps)

### Running the P3-01 adapter

With the queue worker stopped, run `.\venv\Scripts\python.exe -m worker.transcribe_source <source_id>` from `backend`, substituting a registered source ID. The command acquires the worker lock, reads the registered normalized WAV, verifies its size and SHA-256, and emits one JSON object per segment. Times are seconds relative to the start of that WAV. Treat text as untrusted. If the command fails or is interrupted, discard partial output and retry from the start after resolving the cause.

Place the approved multilingual base CTranslate2 files (`model.bin`, `config.json`, `tokenizer.json`, `vocabulary.txt`) under `models/faster-whisper-base` in the configured data directory. The adapter uses only local files. A spawned CPU INT8 worker uses one inference worker and up to `WHISPER_THREADS` threads (default 2, range 1–4), further capped by CPU count and available memory. It decodes 30-second windows independently. Speech continuity across window boundaries awaits evaluation.

For the real inference smoke test, set `$env:CLIPFORGE_TEST_LOCAL_WHISPER = '1'` and run `.\backend\venv\Scripts\python.exe -m pytest backend/tests/integration/test_whisper_adapter.py::test_local_base_cpu_inference` from the repository root. This uses the production resource preflight and a generated silent WAV. Quality and throughput require separate speech fixtures.

```mermaid
flowchart TB
    subgraph S1["Block A — Ingest"]
        A1["1. Import source media"]
        A2["2. Extract audio"]
    end
    subgraph S2["Block B — Transcription (heavy: Whisper)"]
        B1["3. Load transcription model"]
        B2["4. Transcribe audio"]
        B3["5. Persist transcription artifacts"]
        B4["6. Release transcription model"]
    end
    subgraph S3["Block C — AI intelligence (heavy: Ollama)"]
        C1["7. Load Ollama model"]
        C2["8. Analyze transcript chunks"]
        C3["9. Select and rank highlights"]
        C4["10. Generate editing instructions + social metadata"]
        C5["11. Persist validated AI outputs"]
        C6["12. Unload Ollama model"]
    end
    subgraph S4["Block D — Vision + EDL"]
        D1["13. Lightweight visual analysis"]
        D2["14. Compile EDL"]
    end
    subgraph S5["Block E — Output"]
        E1["15. Render video"]
        E2["16. Validate and export"]
    end

    A1 --> A2 --> B1 --> B2 --> B3 --> B4
    B4 --> C1 --> C2 --> C3 --> C4 --> C5 --> C6
    C6 --> D1 --> D2 --> E1 --> E2
```

**Block discipline:** only one *heavy* block is resident at a time. Between Block B and Block C the transcription model is released and its release **verified** before the Ollama model loads.

## 3. Stage contracts

`H` = heavy (memory-gated), `M` = medium, `L` = light. Every row is a job checkpoint.

| # | Stage | Class | Inputs | Outputs (artifact) | Key validation | Failure behavior | Cache key |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Import source media | L | YouTube URL or uploaded file | `source.<ext>` + `source_meta.json` | URL allow-list & host validation; file size/type limits; path traversal check; `ffprobe` must parse | Fail with actionable reason; nothing partial retained | URL hash / upload hash |
| 2 | Extract audio | M | `source.<ext>` | `audio.wav` (normalized, mono 16 kHz for ASR) | duration > 0; sample rate valid; file non-empty | Fail; clean partial | source hash + audio profile |
| 3 | Load transcription model | H | profile settings | loaded model handle (not on disk) | model exists locally; RAM preflight passes; unload of prior model verified | `waiting_memory` or model-missing error | n/a (state) |
| 4 | Transcribe audio | H | `audio.wav`, language | `transcript_raw.json` | every segment has valid `[start,end]`; words ordered; language detected/allowed | Retry once with lower threads; then fail; keep audio | audio hash + model + language |
| 5 | Persist transcription artifacts | L | `transcript_raw.json` | `transcript_v1.json` (normalized, `segment_id`, `word_id`) | monotonic timestamps; no overlaps; IDs unique; text non-empty or explicit empty-result | Fail hard (data integrity) | transcript content hash |
| 6 | Release transcription model | H | resident Whisper | verified-unloaded state | model no longer resident | Fail-safe: halt before AI block with clear error | n/a (state) |
| 7 | Load Ollama model | H | model id, ctx size | resident model | service reachable; model exists; RAM preflight passes | `waiting_memory` / unreachable → retryable error | n/a (state) |
| 8 | Analyze transcript chunks | H | `transcript_v1.json` | `analysis_chunks.json` | every chunk ≤ context budget; Pydantic schema valid; referenced IDs exist | ≤2 retries then degrade to rule-based analysis | transcript hash + model + prompt version |
| 9 | Select and rank highlights | H | chunk digests + rules | `highlights.json` | segment IDs valid; duration within configured bounds; overlap/dedup rules; scores in range | Degrade to rule-based candidate picker; never invent timestamps | analysis hash + scoring config |
| 10 | Generate editing instructions + social metadata | H | selected highlights | `ai_edits.json`, `social_meta.json` | hook/title/description/hashtags schema-valid; no fabricated claims (must trace to segments) | ≤2 retries; missing fields → defaults + warning | highlight hash + model + prompt version |
| 11 | Persist validated AI outputs | L | AI outputs | versioned artifacts + DB rows | all schemas pass; provenance recorded (model, prompt version, timestamps) | Fail hard | content hash |
| 12 | Unload Ollama model | H | resident model | verified-unloaded state | model absent from resident list | Halt with error before vision/render | n/a (state) |
| 13 | Lightweight visual analysis | M | `source`, highlight ranges | `vision.json` (sampled frames, face boxes, framing suggestions) | sampled-frame budget respected; boxes within frame bounds | Degrade → center-crop fallback; never block the pipeline | source hash + sample config + ranges |
| 14 | Compile EDL | L | highlights + vision + captions plan | `edl_v1.json` (+version rows) | full EDL schema validation; all segment/word references resolve; durations consistent; 9:16 crop legal | Fail hard — **no render without a valid EDL** | inputs hash |
| 15 | Render video | H | `source` + EDL + profile | `preview.mp4` (480p) / `render.mp4` (final) | FFmpeg exit 0; output parseable; duration matches EDL ± tolerance; non-zero size | Retry once with reduced threads/quality; then fail; remove partial | EDL version + profile |
| 16 | Validate and export | L | `render.mp4` | `export_<clip>.mp4` + `export_report.json` | resolution ≥ requested; duration tolerance; audio present; decodable sample frames; file playable | Fail with specific reason; keep render for diagnosis | render hash + export profile |

P2-05 implements a standalone `inspect_source` worker job for already acquired uploads/YouTube sources. It persists validated FFprobe facts and provenance in the source record, with a typed source-detail API and explicit inspection submission. Acquisition and inspection remain separate operations; the full stage-1/pipeline orchestrator is not implemented yet. The logical source-metadata payload is stored in SQLite at this checkpoint, without writing a sidecar into protected sources; the read-only artifact registry arrived with P2-08. Audio extraction and later stages are not started by inspection.

### P2-06 implemented audio stage

Audio extraction is an explicit queued `extract_audio` operation after successful inspection; acquisition and inspection do not automatically start it. The existing single worker serializes this medium stage with all other jobs. No transcription, proxy generation or automatic pipeline orchestrator is included.

Profile `asr-v1-mono-16000-s16-loudnorm-I-23-TP-2-LRA7` selects the lowest-index inspected audio stream, downmixes to mono and applies single-pass FFmpeg `loudnorm` (target −23 LUFS, true peak −2 dBTP, LRA 7), then resamples to 16 kHz signed 16-bit PCM WAV. These are processing targets, not a guarantee for every recording or measured ASR quality. Silent audio remains silent and valid; video without an audio stream fails AUDIO_MISSING. Changing profile semantics requires a new profile version.

The SHA-256 cache key includes source SHA-256, selected stream index and the complete versioned profile. Cache reuse is scoped to the source within its project. A hit requires matching registered metadata, a confined derived path, matching file size/hash and a complete, positive-duration mono/16 kHz/16-bit PCM data chunk. Missing, malformed, obsolete or damaged cache entries cause extraction to a new unique file; old generated files are left for later retention work. Source size/hash are verified before and after both extraction and cache validation.

The worker streams output into its own `tmp/audio_<uuid>.part`, validates WAV samples and hashes with bounded reads, then publishes `projects/<project_id>/derived/audio_art_<uuid>.wav` using a Windows same-volume rename that refuses replacement. Only the current running owner with a live lease, no cancellation, unchanged source and active project can register the artifact/checkpoint transaction. Cancel/failure removes only this invocation's scratch and unregistered output. A crash between file publication and SQL commit may leave a complete unreferenced derived file; it is never mistaken for a cache hit.

FFmpeg uses CPU execution and configured thread caps, fixed list argv, no shell, local-file/container restrictions, disabled MOV external references, bounded probe effort/allocations and 64 KiB diagnostic cap. Cancellation, deadline, stderr overflow, nonzero exit or disk-floor breach terminates and reaps the child. Disk preflight accounts for 32 PCM bytes per millisecond plus one second of tolerance and header allowance; the output file is capped and truncation rejected. RIFF-size overflow is refused rather than publishing an unusable WAV. `AUDIO_TIMEOUT_SECONDS` bounds the whole operation. No source is edited, moved or deleted, and no whole recording is loaded into memory.

### P2-07 implemented preview proxy stage

Preview proxy generation is an explicit queued `generate_proxy` operation after successful inspection; acquisition and inspection do not automatically start it. The existing single worker serializes this medium stage with all other jobs. No transcription, editor scrubbing UI or automatic pipeline orchestrator is included.

Profile `preview-480p-short480-max<preview_height>-v1-libx264-ultrafast-crf28-aac-faststart` encodes an MP4 with CPU `libx264` `ultrafast`/CRF 28, `yuv420p`, `+faststart`, optional first audio stream as AAC, and stripped metadata/chapters. Output dimensions are computed from inspected display dimensions (rotation-aware): the shorter side targets 480, the longer side is capped by `PREVIEW_HEIGHT` (default 854), aspect ratio is preserved, dimensions are made even, and sources are never upscaled. Changing `PREVIEW_HEIGHT` or profile semantics changes the profile string and therefore invalidates the cache. These encoder settings are approved defaults, not benchmarks.

The SHA-256 cache key includes source SHA-256 and the complete versioned profile. Cache reuse is scoped to the source within its project. A hit requires matching registered metadata, a confined derived path, matching file size/hash, exact expected dimensions and a probed duration within 1000 ms of the source. Missing, malformed, obsolete or damaged cache entries cause generation to a new unique file; old generated files are left for later retention work. Source size/hash are verified before and after both generation and cache validation.

The worker encodes into its own `tmp/proxy_<uuid>.part`, validates the result with bounded FFprobe (video stream, exact dimensions, duration tolerance) and hashes with bounded reads, then publishes `projects/<project_id>/derived/preview_art_<uuid>.mp4` using a Windows same-volume rename that refuses replacement. Only the current running owner with a live lease, no cancellation, unchanged source and active project can register the artifact/checkpoint transaction in one SQLite writer transaction, emitting `proxy_ready` and the stage-2 checkpoint. Cancel/failure removes only this invocation's scratch and unregistered output. A crash between file publication and SQL commit may leave a complete unreferenced derived file; it is never mistaken for a cache hit.

FFmpeg uses CPU execution and configured thread caps, fixed list argv, no shell, local-file/container restrictions, disabled MOV external references, bounded probe effort/allocations and 64 KiB diagnostic cap. Cancellation, deadline, stderr overflow, nonzero exit or disk-floor breach terminates and reaps the child. Disk preflight accounts for the source size and the output is sanity-bounded at twice the source size plus slack (not a benchmark); actual free-space polling enforces `DISK_FLOOR_BYTES` during the run. `PROXY_TIMEOUT_SECONDS` bounds the whole operation. No source is edited, moved or deleted, and no whole video is loaded into memory.

## 4. Stage implementation contract

Each stage module must expose:

```python
class Stage(Protocol):
    id: StageId                 # stable, e.g. "transcribe"
    kind: Literal["light", "medium", "heavy"]
    version: str                # bump to invalidate cache

    def inputs(ctx) -> StageInputs: ...        # artifact refs + params
    def estimate(ctx) -> ResourceEstimate: ...  # for the memory gate
    def preflight(ctx) -> PreflightResult: ... # ram, disk, capability checks
    def run(ctx) -> StageResult: ...            # writes artifacts, returns outputs
    def validate(ctx, result) -> None: ...      # raises StageValidationError
    def cleanup(ctx) -> None: ...               # remove partials on cancel/fail
```

`StageResult` carries: artifacts (path + hash), metrics (duration, peak RSS if measurable), warnings, and a human-readable progress callback handle.

## 5. Data flow diagram (artifact-centric)

```mermaid
flowchart LR
    SRC["source.mp4"] --> P1["1 ingest"]
    P1 --> META["source_meta.json"]
    SRC --> P2["2 extract audio"]
    P2 --> WAV["audio.wav"]
    WAV --> P4["4 transcribe"]
    MD1["Whisper resident"] -.-> P4
    P4 --> RAW["transcript_raw.json"]
    RAW --> P5["5 persist"]
    P5 --> TR["transcript_v1.json"]
    TR --> P8["8 analyze chunks"]
    MD2["Ollama resident"] -.-> P8
    P8 --> CHUNKS["analysis_chunks.json"]
    CHUNKS --> P9["9 select + rank"]
    P9 --> HL["highlights.json"]
    HL --> P10["10 edit + social metadata"]
    P10 --> EDITS["ai_edits.json"]
    P10 --> SOC["social_meta.json"]
    SRC --> P13["13 vision"]
    P13 --> VIS["vision.json"]
    HL --> P14["14 compile EDL"]
    VIS --> P14
    TR --> P14
    EDITS --> P14
    P14 --> EDL["edl_v1.json"]
    EDL --> CAP["15 captions"]
    CAP --> ASS["captions.ass"]
    SRC --> P15["15 render"]
    EDL --> P15
    ASS --> P15
    P15 --> REN["render.mp4"]
    REN --> P16["16 export"]
    P16 --> EXP["export.mp4"]
```

## 6. Caching strategy

**Principle:** derived artifacts are keyed by their actual inputs. Editing the caption text or a crop must invalidate **only** stages 14–16.

| Change made by user | Stages invalidated | Stages reused |
| --- | --- | --- |
| Caption text correction | 14, 15, 16 | everything else |
| Caption style preset | 14, 15, 16 | everything else |
| Crop / framing adjustment | 13(optional), 14, 15, 16 | transcript + AI outputs |
| Effect toggle (zoom, jump cut) | 14, 15, 16 | transcript + AI outputs |
| Different source file | everything | none |
| Different language / re-transcribe | 3–16 | ingest + audio |
| Different LLM model or prompt version | 8–16 | transcription, vision |
| Re-rank highlights only | 9–16 | analysis, transcription |
| Export resolution change | 15, 16 | all analysis |

Invalidation is **declarative**: each stage declares its cache key from its inputs (see the cache-key column), and the job runner compares keys. No manual cache clearing.

## 7. Failure and retry policy

| Class | Behavior |
| --- | --- |
| Transient (Ollama unreachable, busy DB) | Retry with exponential backoff, bounded attempts |
| Validation (schema fail) | Bounded retries (AI stages ≤ 2) then degrade to a safe default + user warning |
| Resource (memory refusal, disk) | `waiting_memory` / preflight failure — retryable, explained |
| Resource (child OOM) | Kill children, clean partials, retry once with **lower thread cap**, then fail |
| Capability (missing `libass`, model absent) | Hard fail with actionable instruction |
| Cancellation | Cooperative; children terminated; partials removed; status `cancelled` |
| Corrupt artifact | Delete artifact, restart that stage only — never the whole pipeline |

**Never restart the entire pipeline because one stage failed.** Acceptance criterion 12 of the MVP requires recovery without that.

## 8. Progress reporting

- Each stage reports `stage_index / 16` as the coarse percentage plus a stage-local progress value (e.g. FFmpeg `-progress` output, transcription segment index, chunk index).
- Progress is **persisted** first, then pushed over SSE — a reconnecting browser replays current state.
- Long stages subdivide into reported steps (chunks/segments) so the bar moves.

## 9. Rules

1. No stage may read the whole video into memory — stream only.
2. No stage writes to source media ([ADR-007](../decisions/007-non-destructive-editing.md)).
3. No AI output reaches a subprocess as a command string; EDL fields feed known FFmpeg templates ([ADR-006](../decisions/006-edit-decision-list.md)).
4. Heavy stages cannot start without a passing memory preflight.
5. Every stage writes its artifact before reporting success.
6. The pipeline must be resumable from any completed stage.

## 10. Acceptance criteria

- [ ] A job interrupted at stage N resumes at stage N+1 without redoing 1..N.
- [ ] Changing caption text re-renders without re-transcribing or re-calling Ollama.
- [ ] Whisper is verified unloaded before the Ollama load begins.
- [ ] No stage reads an entire media file into memory.
- [ ] Every stage has an explicit failure mode, cache key, and validation step.
- [ ] Failure of any single stage never requires restarting the whole pipeline.

## 11. Future improvements

Parallel *light* stages (never heavy) · artifact deduplication across projects · adaptive sampling rates for vision · stage timing telemetry feeding the benchmark dashboard.
