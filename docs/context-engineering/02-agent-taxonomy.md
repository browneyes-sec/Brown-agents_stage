# Agent Taxonomy

Each agent has: **role**, **inputs**, **outputs**, **tools**, **memory collections**, **safety profile**.

Safety profiles:
- `defensive` — no scope check needed, but red-team-adjacent output is refused.
- `redteam-scoped` — every task gated by `RedTeamScope.check(task)`.

---

## threat_hunter

| Field | Value |
|---|---|
| Role | Generate and execute hypothesis-driven threat hunts over telemetry. |
| Inputs | `HuntTask` (timeframe, scope, ATT&CK technique IDs, telemetry sources) |
| Outputs | `HuntPlan` (hypotheses, queries, expected evidence, false-positive notes) |
| Tools | `memory_retriever`, ATT&CK lookup, telemetry-query planner (read-only) |
| Memory | reads: `threat_intel`, `prior_hunts`; writes: `hunt_findings` |
| Safety | `defensive` |

## detection_engineer

| Field | Value |
|---|---|
| Role | Author and refine detection rules (Sigma / KQL / SPL / YARA / Suricata). |
| Inputs | `DetectionTask` (technique, log source, target SIEM, FP constraints) |
| Outputs | Rule text + metadata + test cases + tuning notes. |
| Tools | `memory_retriever`, rule-linter stubs, ATT&CK lookup |
| Memory | reads: `detection_library`, `hunt_findings`; writes: `detection_library` |
| Safety | `defensive` |

## incident_triage

| Field | Value |
|---|---|
| Role | Reconstruct timelines, score severity, suggest containment steps. |
| Inputs | `IncidentTask` (alerts, artifacts, timeline fragments, case_id) |
| Outputs | Timeline, severity, IOC list, ATT&CK mapping, containment checklist. |
| Tools | `memory_retriever`, IOC enrichment (public sources only) |
| Memory | reads: `threat_intel`, `case_history`; writes: `case_history` |
| Safety | `defensive` |

## report_writer

| Field | Value |
|---|---|
| Role | Produce SOC / IR / exec reports from upstream findings. |
| Inputs | `ReportTask` (audience, findings refs, format) |
| Outputs | Markdown report with structured sections; redacts restricted fields. |
| Tools | `memory_retriever` |
| Memory | reads: `hunt_findings`, `case_history`, `detection_library`; writes: `reports` |
| Safety | `defensive` |

## memory_retriever

| Field | Value |
|---|---|
| Role | Single, audited entry point for ChromaDB reads/writes. |
| Inputs | `MemoryQuery` or `MemoryWrite` (collection, filter, k, payload, metadata) |
| Outputs | Records or write receipts. |
| Tools | ChromaDB client only. |
| Memory | All collections, but enforces classification + TLP filtering per caller. |
| Safety | `defensive` |

## orchestrator / planner (not an LLM agent per se)

| Field | Value |
|---|---|
| Role | Decompose tasks, route to agents, manage handoffs, retries, audit. |
| Inputs | Top-level `Task` |
| Outputs | `RunResult` (tree of agent outputs + audit refs) |
| Tools | OpenClaw (or local planner stub), all agents |
| Memory | reads: `case_history` (light), writes: `audit` |
| Safety | Inherits the strictest profile of any agent in its plan. |

## redteam_emulator (gated, optional)

| Field | Value |
|---|---|
| Role | Generate **adversary emulation plans** (TTPs, sequencing) for scoped infra. Never generates working exploit code. |
| Inputs | `EmulationTask` + valid `RedTeamScope` token |
| Outputs | Emulation plan (ATT&CK-mapped), paired detection counterparts. |
| Tools | `memory_retriever`, ATT&CK lookup, `RedTeamScope.check` (mandatory) |
| Memory | reads: `threat_intel`, `engagement_scope`; writes: `engagement_plans` |
| Safety | `redteam-scoped` (REQUIRED) |

If `RedTeamScope.check` fails, this agent must refuse and emit an audit event with reason `scope_denied`.
