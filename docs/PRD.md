# Product Requirements Document (PRD) — ClipForge AI

`STATUS: APPROVED` · `Version: 0.1 (Phase 0)`

**Authoritative for:** product requirements and quality bars.
**Owns nothing about scope boundaries** — see [MVP_SCOPE.md](MVP_SCOPE.md).
**Owns nothing about implementation** — see [ARCHITECTURE.md](ARCHITECTURE.md) and `docs/technical/`.

---

## 1. Purpose

ClipForge AI transforms long-form source video into publishable vertical short-form clips locally, with AI-assisted editorial decisions and deterministic media execution.

## 2. Users

| Persona | Description | Primary need |
| --- | --- | --- |
| **Solo creator (primary)** | One person, one Windows machine, moderate hardware. Publishes to YouTube Shorts and Facebook Reels. | Turn a 30–120 minute recording into clips without paying per clip or uploading private footage. |

There is exactly one user and one machine in the MVP. No accounts, no roles, no multi-tenancy. See `FUTURE` items in [MVP_SCOPE.md](MVP_SCOPE.md).

## 3. Primary workflow

`STATUS: APPROVED`

1. Open the local web application.
2. Paste a YouTube URL the user is authorized to use, or upload a local video file.
3. Configure clip settings (duration, count, language, model, output profile).
4. Import the source video.
5. Extract and transcribe the audio.
6. Analyze the transcript with Ollama.
7. Identify standalone highlights.
8. Select ~60-second segments.
9. Convert horizontal video to vertical 9:16.
10. Detect faces and identify the active speaker where feasible.
11. Automatically reframe.
12. Remove unnecessary pauses.
13. Add animated captions.
14. Add zoom-ins, jump cuts, and restrained visual effects.
15. Generate an on-screen hook.
16. Generate title, description, and hashtags.
17. Preview generated clips.
18. Edit and customize manually.
19. Export MP4.

Steps 10 and 11 have a guaranteed fallback (center-crop + manual adjustment) — see [VISION_ENGINE.md](technical/VISION_ENGINE.md).

## 4. Functional requirements

`STATUS: APPROVED` · IDs are referenced from [TASKS.md](TASKS.md).

### 4.1 Project and source management
- **FR-01** Create, list, rename, and delete local projects.
- **FR-02** Import an authorized YouTube URL via `yt-dlp`, or upload a local file.
- **FR-03** Extract source metadata (duration, resolution, codec, fps, audio layout) with `ffprobe`.
- **FR-04** Persist all project state locally; reopening the app restores every project.

### 4.2 Media preparation
- **FR-05** Extract audio to a normalized intermediate format without modifying the source.
- **FR-06** Build a low-resolution preview proxy (480p default) for interactive preview.
- **FR-07** All media handling streams from disk; no whole-file loads into memory.

### 4.3 Transcription
- **FR-08** Transcribe with Faster-Whisper using CPU INT8 inference.
- **FR-09** Produce **word-level timestamps**.
- **FR-10** Support English, Filipino, and mixed Taglish input with configurable language (`auto` detection allowed).
- **FR-11** Persist transcripts as queryable structured artifacts, not opaque blobs.

### 4.4 AI editorial intelligence
- **FR-12** Analyze the transcript hierarchically without ever sending the full transcript in one prompt.
- **FR-13** Select highlights that stand alone and carry a hook, value, emotion, story, or conclusion.
- **FR-14** Score each candidate across the editorial weights in §6.
- **FR-15** Validate that every AI-proposed timestamp maps to real transcript segments and words — the model never invents timestamps.
- **FR-16** Generate an on-screen hook, a title, descriptions for YouTube and Facebook Reels, and hashtags.
- **FR-17** Present all AI scores as editorial estimates, explicitly not virality predictions.

### 4.5 Editing and rendering
- **FR-18** Produce a validated [EDL](technical/EDL_SPECIFICATION.md) for every clip before any render starts.
- **FR-19** Reframe to 9:16 using tracked faces/speakers, with center-crop fallback.
- **FR-20** Remove silences, apply jump cuts, rule-based zooms, and audio normalization.
- **FR-21** Generate animated ASS captions rendered with libass.
- **FR-22** Render a fast preview at 480p and a final export at 1080 × 1920 (720 × 1280 available as a lower-resource option).
- **FR-23** Never modify original source media.

### 4.6 Editing workspace
- **FR-24** Browse generated clips in a gallery with preview playback.
- **FR-25** Perform non-destructive edits: trim, caption text correction, caption style, crop adjustment, effect toggles, metadata editing.
- **FR-26** Every manual edit writes to the EDL and requires re-render of that clip only.

### 4.7 Jobs and reliability
- **FR-27** Run all long work in a persistent background worker with a SQLite-backed queue.
- **FR-28** Stream real-time progress over Server-Sent Events.
- **FR-29** Support cancellation, retry, and checkpoint recovery per stage.
- **FR-30** Surface hardware diagnostics and recommended settings.

## 5. Non-functional requirements

| ID | Requirement | Target |
| --- | --- | --- |
| **NFR-01** | Runs with no paid API | Hard requirement |
| **NFR-02** | Default path requires no GPU | Hard requirement |
| **NFR-03** | Stays within configured system memory reserve | Hard requirement — see [RESOURCE_MANAGEMENT.md](technical/RESOURCE_MANAGEMENT.md) |
| **NFR-04** | Source files untouched | Hard requirement |
| **NFR-05** | Loopback-only service binding | Hard requirement — see [SECURITY.md](technical/SECURITY.md) |
| **NFR-06** | Jobs survive refresh/restart | Hard requirement |
| **NFR-07** | Processing time on this hardware | `OPEN QUESTION` — must be benchmarked, never assumed |
| **NFR-08** | All performance figures labeled | Estimates until measured |

## 6. Editorial scoring model

`STATUS: APPROVED (weights) · PROPOSED (implementation)`

| Signal | Weight | Question it answers |
| --- | --- | --- |
| Opening hook | 25% | Does the first 3 seconds earn attention? |
| Standalone context | 20% | Can a viewer with no prior context follow it? |
| Audience value | 20% | Does the viewer gain something? |
| Emotional impact | 15% | Is there a felt reaction? |
| Story and payoff | 10% | Is there a beginning and a resolution? |
| Pacing | 10% | Does it move without dead air? |

**Rejection rules:** discard clips that are misleading, repetitive, incomplete, context-dependent, or that alter the speaker's meaning. Never fabricate a quote or claim.

**Presentation rule:** the UI must label scores as *editorial estimates*.

## 7. Language support

| Language | MVP status |
| --- | --- |
| English | Required |
| Filipino / Tagalog | Required |
| Taglish (mixed) | Evaluate — quality depends on the selected Whisper model (`OPEN QUESTION`) |

## 8. Quality bar

A clip is acceptable when:

1. It is coherent from a cold start — no missing context.
2. Captions are word-synchronized and legible at phone size.
3. Faces remain inside the vertical frame for the whole clip, or the fallback framing is applied and the user is told.
4. No sentence is cut mid-word by a jump cut.
5. The title/description/hashtags reflect only what is actually said.
6. The exported file plays at the requested resolution.

The verification procedure for these lives in [DEFINITION_OF_DONE.md](development/DEFINITION_OF_DONE.md).

## 9. Out of product

Automatic posting, scheduling, analytics, accounts, payments, cloud deployment, B-roll generation, voiceover generation, and multi-agent autonomy are all excluded. See [MVP_SCOPE.md](MVP_SCOPE.md).

## 10. Related documents

[MVP_SCOPE.md](MVP_SCOPE.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [technical/PROCESSING_PIPELINE.md](technical/PROCESSING_PIPELINE.md) · [ROADMAP.md](ROADMAP.md) · [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md)
