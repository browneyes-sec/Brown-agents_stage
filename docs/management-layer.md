# Management Layer

The **management layer** sits above the orchestrator and below the CLI. It
owns the mapping between operations (the three recommended workflows) and
agent suites (curated chains of agents + tool bindings), plus the
**Defensive Tasking Protocol** (DTP) packet shape used everywhere.

```
                ┌──────────────────────────┐
                │  brage CLI (operator)    │
                └──────────────┬───────────┘
                               │ DTP packet
                               ▼
                ┌──────────────────────────┐
                │  Management layer        │
                │  ├─ SuiteAssessor        │
                │  ├─ SuiteRunner          │
                │  └─ DTP (packet schema)  │
                └─────┬──────────┬─────────┘
                      │          │
              tools/  │          │  orchestrator/
                 registry        OpenClawAdapter
                      │          │
                      ▼          ▼
                ┌──────────────────────────┐
                │  Governance (scope+audit)│
                └──────────────────────────┘
```

## Components

| Module | Purpose |
|---|---|
| `brown_agents.dtp` | DTP packet schema, builders, audit helpers |
| `brown_agents.management.assessor` | `SuiteAssessor`, default suites for the three operations |
| `brown_agents.management.runner` | `SuiteRunner` — applies scope, invokes tools (dry-run), dispatches agents through the orchestrator |
| `brown_agents.tools` | LangChain-style tool protocol + registry (`default_registry`) |
| `brown_agents.mcp` | MCP manifest + read-only stdio stub |

## Operations and suites

Three operations ship by default; each maps to a `SuiteSpec`:

| Operation | Suite | Safety profile | Default mode |
|---|---|---|---|
| `osint` | `osint_enrichment` | defensive | `human_review` |
| `validation` | `authorized_validation_planning` | redteam-scoped | `dry_run` |
| `triage` | `defensive_triage_and_reporting` | defensive | `human_review` |

Use `brage agents suite assess --operation <op>` to inspect a suite and its
alternatives.

## DTP packet lifecycle

1. The CLI (or an MCP client) calls `build_task_packet(...)`. The packet is
   validated against the DTP schema.
2. `SuiteRunner.run(suite, packet, dry_run=True)` is invoked.
3. For redteam-scoped suites, the runner loads `REDTEAM_SCOPE_FILE` and
   enforces `RedTeamScope.check(target_keys, ttps)`. Refusals are recorded
   on the packet and audited.
4. For each tool in the suite, `tool.invoke(payload, packet)` runs. If the
   suite is in dry-run mode (default), only `ToolPlan` data is returned;
   the runner never executes the planned commands.
5. The orchestrator dispatches agents through `OpenClawAdapter`, which falls
   back to `LocalPlanner` when OpenClaw is unconfigured.
6. All steps emit JSONL audit events through `AuditLog`.

## Safety invariants

- The runner **never** invokes a tool with `safety_class=active_authorized`
  unless the caller explicitly passes `dry_run=False` AND the DTP packet
  carries `safety.execution_mode=authorized` with a scope reference and at
  least one approval.
- Redteam-scoped suites refuse without a valid `RedTeamScope` token.
- Always-blocked TTPs (T1486, T1485, T1561, T1565, T1491, T1490) cannot be
  added to `allowed_ttps`; `scope_validate` flags them.

## Extending

To add a new operation:

1. Add a `SuiteSpec` entry in
   `src/brown_agents/management/assessor.py::default_suites()`.
2. If the operation needs new tools, add them under `src/brown_agents/tools/`
   and register them in `register_default_tools(...)`.
3. Add a test that asserts the new operation is listed by
   `available_operations()` and that `SuiteAssessor.assess(...)` returns the
   expected primary suite.
4. Document the suite in this file and in `docs/cli.md`.
