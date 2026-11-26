# Project Vision

`STATUS: APPROVED`

## Purpose

ClipForge AI is a **local-first, personal AI video editing application** that turns long-form talking-head content — podcasts, interviews, lectures, conversations — into publication-ready vertical short-form videos, without subscriptions, usage limits, or paid AI APIs.

## The problem

Commercial AI clip tools (OpusClip, Vizard, and similar products) charge monthly subscriptions, cap processing volume, and sell additional AI credits. They also upload your content to third-party clouds, which matters for material you are not yet ready to publish.

The result for an independent creator is a recurring cost that scales with output, and a privacy tradeoff that is never fully explained.

## The vision

A single application running on the user's own computer that behaves like a small editorial team:

- a **video editor** who finds the cuts,
- a **content strategist** who knows what is worth watching,
- a **creative director** who shapes the hook and the pacing,
- a **social media copywriter** who writes the title, description, and hashtags.

Ollama provides that editorial intelligence locally. FFmpeg performs every deterministic media operation. No cloud AI service is required to complete the core workflow.

## What "done" looks like for the vision

A user opens the app, drops in a video they are authorized to use, and receives back a set of ~60-second vertical clips with animated captions, a sensible reframe, a hook, and platform-ready copy — then previews, tweaks, and exports a 1080 × 1920 MP4. All of it on their own machine, at no per-clip cost.

## Design commitments

| Commitment | Meaning |
| --- | --- |
| **Local-first** | Inference, transcription, editing, and storage all run on this machine. |
| **Privacy by default** | Source media never leaves the disk unless the user exports it. |
| **AI-directed, machine-executed** | The model proposes edits; Python and FFmpeg execute them. An LLM never issues shell commands. |
| **Non-destructive** | Original files are never modified. All edits live in a versioned [EDL](technical/EDL_SPECIFICATION.md). |
| **Quality over volume** | Fewer, better clips beat many mediocre ones. Editorial scoring exists to filter, not to decorate. |
| **Honest about limits** | AI scores are editorial estimates, never predictions of virality. |
| **Hardware humility** | The application must work on modest hardware — see [RESOURCE_MANAGEMENT.md](technical/RESOURCE_MANAGEMENT.md). |
| **Extensible** | Clear module boundaries so features can be added without rewriting the core. |

## Explicit non-goals for the vision

ClipForge AI is not trying to become a cloud platform, a multi-tenant SaaS, or a full professional nonlinear editor. It is a focused tool for one person and one machine. See [MVP_SCOPE.md](MVP_SCOPE.md) for the enforced boundary and [PROJECT_GOALS.md](PROJECT_GOALS.md) for measurable targets.

## Long-term horizon

Beyond the MVP, the vision accommodates (but does not commit to) automated social publishing, scheduling, analytics, richer timeline editing, and better AI models as hardware improves. These are tracked as `FUTURE` items in [ROADMAP.md](ROADMAP.md) and are never allowed to block the MVP.
