# ADR-0001: OpenClaw as primary orchestrator with LocalPlanner fallback

- **Status**: accepted
- **Date**: 2026-05-12
- **Deciders**: principal architect (security), platform

## Context

The MAF needs a multi-agent orchestrator that can:

- Decompose analyst tasks into per-agent sub-tasks.
- Route between specialized agents (`threat_hunter`, `detection_engineer`, `incident_triage`, `report_writer`, `memory_retriever`) with structured handoffs.
- Enforce per-call budgets and emit audit events.
- Be testable offline, since we run unit tests without network and operators sometimes work in air-gapped environments.

We considered (a) building our own orchestration in-tree, (b) LangChain/LangGraph, (c) OpenClaw.

## Decision

We adopt **OpenClaw** as the primary orchestrator. The framework integrates via a thin `OpenClawAdapter` in `src/brown_agents/orchestrator/openclaw_adapter.py`. If OpenClaw is unreachable or its SDK is not installed, the adapter transparently falls back to a deterministic in-process `LocalPlanner`. This keeps development, testing, and constrained environments fully functional without an OpenClaw dependency.

The adapter's public API is stable so swapping in the real client is a one-place change inside `_run_openclaw`.

## Consequences

**Positive**
- Single, swappable integration point.
- Offline-first: unit tests and dev loops do not require network.
- The fallback planner is rule-based, predictable, and auditable.

**Negative**
- The `LocalPlanner` only covers our canonical task kinds (`hunt`, `detect`, `triage`, `report`, generic memory). Anything more sophisticated needs OpenClaw.
- Two execution paths to test (OpenClaw on/off) — mitigated by keeping the adapter's contract narrow.

## Alternatives considered

- **In-tree orchestrator**: rejected — duplicates OpenClaw and locks us into bespoke ops.
- **LangChain/LangGraph**: rejected as primary because the project standardizes on OpenClaw; we may still use LangChain primitives for individual tools.

## Safety / security impact

Neutral. Both execution paths route through the same `BaseAgent` and emit the same `RedTeamScope` / audit events. The orchestrator must inherit the strictest safety profile of any agent in its plan (see `docs/context-engineering/02-agent-taxonomy.md`).
