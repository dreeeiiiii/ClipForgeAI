# Project Goals

`STATUS: APPROVED`

Purpose: translate the [vision](PROJECT_VISION.md) into concrete, testable goals. Each goal names the metric that proves it and the document that owns its details.

## Goal 1 — Zero marginal cost

**Goal:** producing one clip or one thousand clips costs nothing beyond electricity.

- No mandatory paid API. No credits. No subscription.
- Every AI call goes through the local [Ollama](technical/AI_ENGINE.md) installation.
- **Measure:** the entire MVP acceptance workflow completes with no outbound paid-API credentials configured.

## Goal 2 — Genuine local privacy

**Goal:** source media, transcripts, and generated clips stay on this machine.

- All artifacts under the local workspace (see [STORAGE.md](technical/STORAGE.md)).
- Network access is used only for authorized source import, dependency installation, and model downloads.
- **Measure:** no outbound request carries transcript or media content during processing.

## Goal 3 — Editor-grade output quality

**Goal:** exported clips are publishable without re-editing in a second tool.

- Coherent ~60-second highlight with a real opening hook.
- Synchronized, styled, animated captions readable at phone size.
- Stable vertical framing that keeps faces in view.
- Title, description, hashtags, and an on-screen hook generated for each clip.
- **Measure:** passes the human review checklist in [DEFINITION_OF_DONE.md](development/DEFINITION_OF_DONE.md) and the acceptance criteria in [MVP_SCOPE.md](MVP_SCOPE.md).

## Goal 4 — Runs on the actual hardware

**Goal:** the full pipeline completes on a machine with **7.3 GB usable RAM and no discrete GPU**.

- CPU-first inference and rendering.
- One heavy processing stage at a time; dynamic system-wide memory management.
- No CUDA or GPU-encoder assumption anywhere in the default path.
- **Measure:** end-to-end run stays within the configured system safety reserve and never triggers OS out-of-memory termination. See [RESOURCE_MANAGEMENT.md](technical/RESOURCE_MANAGEMENT.md).

## Goal 5 — Resilient long-running work

**Goal:** a two-hour podcast does not require babysitting.

- Jobs survive browser refreshes and application restarts.
- Stages checkpoint; failures resume rather than restart.
- Cancellation is responsive and cleans up temporary files.
- **Measure:** kill the worker mid-pipeline, restart, and the job resumes from the last completed stage without corrupting artifacts.

## Goal 6 — Recoverable without expert intervention

**Goal:** common failures produce an actionable message and a retry path.

- Every stage defines its failure behavior and retry policy.
- Errors are classified, not dumped raw to the user.
- **Measure:** no documented failure case requires manually deleting the database or the workspace to recover.

## Goal 7 — Understandable and maintainable

**Goal:** a future contributor (including an AI agent) can locate and change any behavior in minutes.

- One authoritative document per subject, indexed in [`docs/INDEX.md`](INDEX.md).
- Module boundaries that match feature boundaries.
- Architecture decisions recorded as ADRs rather than folklore.
- **Measure:** every module in [ARCHITECTURE.md](ARCHITECTURE.md) maps to exactly one directory in [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md).

## Goal 8 — Honest about AI output

**Goal:** the interface never overstates what the model produced.

- Scores labeled as editorial estimates.
- No fabricated quotes or claims; transcript-derived text must be traceable to source segments.
- **Measure:** every displayed score carries an "estimate" label; every generated caption maps to real word timestamps.

## Anti-goals

These would indicate the project has drifted:

- Adding a cloud dependency to the core path.
- Adding parallel heavy stages to chase speed on 7.3 GB of RAM.
- Expanding into a full Premiere/CapCut-class timeline editor during the MVP.
- Shipping a feature that cannot be demonstrated end-to-end on this hardware.

## Related documents

- Scope boundary: [MVP_SCOPE.md](MVP_SCOPE.md)
- Product requirements: [PRD.md](PRD.md)
- Phase plan: [ROADMAP.md](ROADMAP.md)
- Hardware constraints: [TECH_STACK.md](TECH_STACK.md)
