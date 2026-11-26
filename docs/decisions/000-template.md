# ADR Template

`Status: Template` · `Use for: all future architecture decision records`

Copy this file to `docs/decisions/NNN-short-kebab-decision.md`, replace the numbering, and fill every section. If a section does not apply, write `None.` — never delete it.

---

## ADR-NNN: <Decision title>

| Field | Value |
| --- | --- |
| **Status** | `Proposed` \| `Accepted` \| `Superseded by ADR-NNN` \| `Deprecated` |
| **Date** | YYYY-MM-DD |
| **Deciders** | project owner, contributing agent |
| **Consulted** | *(people/docs consulted)* |
| **Informed** | *(who needs to know)* |

## Context

What situation forces a decision now? Include:

- The forces at play (technical, product, hardware, cost).
- Constraints that are non-negotiable (e.g. local-first, 7.3 GB RAM, no paid APIs).
- Links to the requirements or specs that create the pressure.

Be specific to this project. Generic context makes the ADR useless later.

## Decision

The choice we are making, stated as an active voice sentence, specific enough to be implemented and to be *wrong* if we got it wrong.

Include the concrete defaults (versions, limits, models, file locations) that make the decision operational.

## Consequences

### Positive

- What becomes easier, cheaper, or safer.

### Negative

- What becomes harder or is given up. Be honest; every ADR has costs.

### Risks

- What could make this decision fail, and how we would notice.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| *(option A)* | *(specific reason — not "too complex" without explanation)* |
| *(option B)* | *(specific reason)* |

## Compliance

How a developer or reviewing agent can tell whether the codebase still honors this ADR. Typically: a grep pattern, a module that must not import another, a test that must exist.

## Related

- ADRs: *(ADR numbers)*
- Specs: `docs/…`
- Tasks: `TASKS.md` task IDs
