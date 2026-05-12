# Context Packets

A **context packet** is the structured envelope handed to an agent on every invocation. It is the single source of truth for what the agent sees.

## Shape

```python
class ContextPacket(BaseModel):
    task: AgentTask                       # the work to do
    case_id: str | None                   # links to case_history
    tenant: str                           # multi-tenant namespace
    env: Literal["dev", "staging", "prod"]
    classification: Literal["public", "internal", "restricted"]
    tlp: Literal["white", "green", "amber", "red"]
    memory_context: list[MemoryRecord]    # retrieved snippets (k-NN + filters)
    tools_available: list[ToolSpec]       # whitelisted tools for this call
    scope_token: RedTeamScopeToken | None # required for redteam-scoped agents
    audit_trace_id: str                   # correlates audit events
    budget: Budget                        # tokens, latency, $ ceiling
```

## Packet construction (orchestrator responsibility)

1. **Resolve tenant + env** from the incoming task.
2. **Pull memory** via `memory_retriever` using the task's filters (technique, IOC, time window) — apply classification/TLP filtering against caller's clearance.
3. **Resolve tools** by intersecting the agent manifest's `allowed_tools` with the env's tool registry.
4. **Attach scope token** if the agent is `redteam-scoped`; refuse to build the packet if no valid token.
5. **Assign trace_id**, budget, and emit `packet.built` audit event.

## Prompt template structure (recommended)

Every agent prompt template is composed of these fixed sections in order:

```
<system>
  role + safety profile + non-negotiable refusal rules
</system>

<world>
  env, tenant, case_id, classification, tlp, time
</world>

<memory>
  retrieved records, each annotated with source, classification, tlp, age
</memory>

<task>
  the structured task
</task>

<tools>
  available tools with concise schemas
</tools>

<output_contract>
  the exact JSON schema or markdown structure the agent must return
</output_contract>
```

## Rules

- **Never** put raw secrets, full credential dumps, or `tlp:red` content in `<memory>` for an agent whose caller clearance is below `restricted`.
- **Always** include the `<output_contract>` — agents must return structured output.
- Memory records older than the agent's `freshness_window` are dropped before insertion.
- Token budget overrun → orchestrator drops lowest-priority memory records first, then truncates `<tools>` descriptions, then refuses with `budget_exceeded`.

## Handoff packets

When agent A hands off to agent B, A produces a `HandoffPacket`:

```python
class HandoffPacket(BaseModel):
    from_agent: str
    to_agent: str
    summary: str                  # what A did, structured
    artifacts: list[Artifact]     # outputs to forward
    next_task: AgentTask
    memory_writes: list[MemoryWrite]   # what A wants persisted (orchestrator applies)
```

Orchestrator: validates handoff against B's manifest, builds B's context packet, persists memory writes, emits audit.
