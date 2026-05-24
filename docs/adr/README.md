# Architecture Decision Records (ADRs)

This directory captures **why** we made significant architectural choices, not just *what* we built. New ADRs MUST follow the template below and be numbered sequentially.

## Status values

- `proposed` — under discussion
- `accepted` — in force
- `superseded by ADR-XXXX` — replaced; keep the file for history
- `deprecated` — no longer relevant

## Template

```markdown
# ADR-XXXX: <Title>

- **Status**: proposed | accepted | superseded by ADR-YYYY | deprecated
- **Date**: YYYY-MM-DD
- **Deciders**: <names / roles>

## Context
What problem are we solving? What forces are at play (technical, regulatory, defensive-posture)?

## Decision
The choice, in one or two paragraphs.

## Consequences
- Positive
- Negative / trade-offs
- Operational impact (rollout, ops, audit)

## Alternatives considered
Briefly, each with why-not.

## Safety / security impact
Specific to this repo: does this expand attack surface, weaken a guardrail, or change data classification?
```

## Current ADRs

| # | Title | Status |
|---|---|---|
| [0001](0001-openclaw-orchestrator.md) | OpenClaw as primary orchestrator with LocalPlanner fallback | accepted |
| [0002](0002-chromadb-memory-layer.md) | ChromaDB for persistent vector memory | accepted |
| [0003](0003-openrouter-provider-abstraction.md) | OpenRouter as primary LLM provider behind `ProviderRouter` | accepted |
| [0004](0004-defensive-governance-guardrails.md) | Defensive-only posture with `RedTeamScope` authorization gate | accepted |
| [0005](0005-skills-and-killchain.md) | Skills layer (Vercel-style) and Cyber Kill Chain integration | accepted |
