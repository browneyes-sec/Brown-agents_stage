# Context Engineering — Overview

This directory defines the **context-engineering framework** for the Brown-agents_stage Multi-Agent Framework (MAF). It is the canonical reference for both human contributors and coding/runtime agents.

## Purpose

A MAF is only as good as the **context** each agent receives. "Context engineering" here means the deliberate design of:

1. **What information** an agent sees (prompts, memory, tools, world state)
2. **In what shape** it sees it (context packets, retrieval, metadata)
3. **Under what constraints** it operates (safety boundaries, scope, audit)
4. **How agents compose** (orchestrator routing, handoff contracts, shared memory)

## Reading order

| # | File | What it covers |
|---|---|---|
| 01 | `01-architecture.md` | High-level architecture of the cybersecurity MAF |
| 02 | `02-agent-taxonomy.md` | Each agent's role, inputs, outputs, tools |
| 03 | `03-context-packets.md` | The shape of context passed to every agent |
| 04 | `04-memory-chromadb.md` | ChromaDB collections, metadata, retention |
| 05 | `05-llm-providers.md` | OpenClaw + OpenRouter abstraction, routing, fallback |
| 06 | `06-red-team-governance.md` | Scope, authorization, allowed/blocked actions, audit |

## Defensive posture

This MAF is **defensive-first**. Every agent inherits a `safety_profile` that determines what tools it can call and what classes of output it may produce. Red-team-adjacent work is allowed only under an explicit, signed `RedTeamScope`. See `06-red-team-governance.md`.
