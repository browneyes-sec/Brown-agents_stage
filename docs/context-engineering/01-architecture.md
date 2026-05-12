# Architecture — Cybersecurity MAF

## Logical diagram

```
                        ┌────────────────────────────┐
                        │   Human Analyst / SOC UI   │
                        └─────────────┬──────────────┘
                                      │
                              tasks / approvals
                                      │
                        ┌─────────────▼──────────────┐
                        │  Orchestrator / Planner    │
                        │  (OpenClaw + planner.py)   │
                        └──┬───────────────────────┬─┘
                           │  dispatch / handoff   │
            ┌──────────────┼───────────────────────┼──────────────┐
            │              │                       │              │
   ┌────────▼──────┐ ┌─────▼────────┐  ┌───────────▼─────┐ ┌──────▼────────┐
   │ threat_hunter │ │ detection_   │  │ incident_triage │ │ report_writer │
   │               │ │ engineer     │  │                 │ │               │
   └────────┬──────┘ └─────┬────────┘  └──────────┬──────┘ └──────┬────────┘
            │              │                      │               │
            └──────┬───────┴──────────┬───────────┴────────┬──────┘
                   │                  │                    │
              ┌────▼────┐       ┌─────▼──────┐      ┌──────▼──────┐
              │ memory_ │       │ governance │      │ LLM provider│
              │retriever│       │ (scope +   │      │ (OpenRouter /│
              │ (Chroma)│       │  audit)    │      │  OpenClaw)  │
              └─────────┘       └────────────┘      └─────────────┘
```

## Components

### Orchestrator
- **OpenClaw** is the primary orchestrator. We integrate via `orchestrator/openclaw_adapter.py`.
- If OpenClaw is unavailable in the environment, the adapter falls back to a local in-process planner (`planner.py`) so the system remains testable and developable offline.
- Orchestrator responsibilities: task decomposition, agent selection, handoff, retry, timeout, audit emission.

### Agents
- Each agent is a class subclassing `BaseAgent` with a YAML **manifest** declaring role, allowed tools, memory collections, model preferences, and safety profile.
- Agents are **stateless between calls**; durable state lives in ChromaDB collections owned by `memory_retriever`.

### LLM provider layer
- Single abstraction: `LLMProvider` protocol.
- Concrete providers: `OpenRouterProvider`, `OpenClawProvider` (uses OpenClaw-routed models).
- `ProviderRouter` picks a provider per request based on (capability, cost-tier, agent preference, fallback chain).

### Memory
- ChromaDB is the only persistent vector store.
- Collections are namespaced `<env>__<tenant>__<purpose>`.
- All writes go through `ChromaMemoryClient` which enforces metadata schema and classification.

### Governance
- `RedTeamScope` gate: every agent that may produce red-team-adjacent output must call `scope.check(task)` before tool/LLM execution.
- `AuditLog` is append-only JSON Lines, structured per event.

## Data flow (typical hunt)

1. Analyst submits task: "Hunt for evidence of T1059.001 (PowerShell) in last 24h".
2. Orchestrator builds a **context packet** (see `03-context-packets.md`) and routes to `threat_hunter`.
3. `threat_hunter` queries `memory_retriever` for relevant prior hunts, IOC context, ATT&CK mappings.
4. `threat_hunter` formulates hypotheses, drafts queries (KQL/Splunk SPL), returns a structured `HuntPlan`.
5. Orchestrator hands off to `detection_engineer` if the analyst accepts a hypothesis → generates Sigma/KQL rules.
6. Findings are written to memory (collection `<env>__<tenant>__hunt_findings`).
7. `report_writer` produces the analyst-facing summary.
8. Every step emits an audit record.

## Failure modes & boundaries

- Provider outage → `ProviderRouter` falls back to next provider; if all fail, return `ProviderUnavailable` error to orchestrator (not a stub answer).
- Scope-denied task → agent returns a structured refusal + defensive alternative; orchestrator surfaces this to the analyst.
- Memory miss → agent proceeds with empty retrieval context and notes it in the result.
- OpenClaw unavailable → adapter logs and uses local planner; behavior should be functionally equivalent for single-tenant dev.
