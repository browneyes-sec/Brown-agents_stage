# Brown-agents — Agent suite

> Defensive-first Multi-Agent Framework. This document is the canonical
> top-level inventory of agents available in this repository, including the
> purple/black-team safe agents added under [`docs/adr/0005-skills-and-killchain.md`](docs/adr/0005-skills-and-killchain.md).
> Every entry below is invokable via `brage run <name>` and audited through
> the DTP packet pipeline.

## Safety posture (read first)

- Every agent stays inside the project's defensive boundary
  ([`CLAUDE.md` §2](CLAUDE.md)).
- `redteam-scoped` agents refuse to run without a signed `RedTeamScope` and a
  documented approval gate. They are *simulation-only*: no exploit code, no
  weaponized payload, no real C2, no persistence, no lateral movement, no
  destructive impact (`ALWAYS_BLOCKED_TTPS`).
- `defensive` agents are read-only or planning-only by default; any
  side-effecting step (PDF render, email send, schedule install) is left to
  the operator.

## Defensive agents

| Agent | Profile | Purpose |
|---|---|---|
| `threat_hunter` | defensive | Hypothesis-driven threat hunts (KQL / Splunk / Sigma drafts). |
| `detection_engineer` | defensive | Author/refine Sigma / KQL / SPL / YARA rules. |
| `incident_triage` | defensive | Timeline reconstruction, severity scoring, containment checklist. |
| `report_writer` | defensive | SOC / IR / exec markdown reports. |
| `memory_retriever` | defensive | Read-only ChromaDB enrichment from prior intel. |
| `kill_chain_analyst` | defensive | 8-phase Cyber Kill Chain defensive mapping. See [`docs/cyberKillchain.md`](docs/cyberKillchain.md). |
| `audit_writer` | defensive | Assemble defensive audit blueprints for PDF/markdown rendering. |
| `notification_coordinator` | defensive | Plan outbound notifications (envelope only; never delivers). |
| `workflow_scheduler` | defensive | Plan recurring workflows (descriptor only; never registers a schedule). |
| `reassessment_planner` | defensive | Plan periodic reassessments against a tracked system. |
| `retake_planner` | defensive | Plan focused control retests against a specific service. |

## Red-team-scoped (simulation-only)

| Agent | Profile | Purpose |
|---|---|---|
| `purple_operator` | redteam-scoped | Coordinate authorized purple-team exercises. Pairs every emulated TTP with a detection counterpart. |
| `adversary_emulator` | redteam-scoped | Tabletop / lab adversary emulation plans. Refuses payloads, exploits, credential dumping, persistence, lateral movement, real C2, evasion, and `ALWAYS_BLOCKED_TTPS`. |

### What 'black-team' means here

In the agent inventory above the word *black-team* is intentionally avoided.
The `adversary_emulator` agent fills the role colloquially called black-team
but is strictly simulation-only — it never generates offensive automation.
The list of capabilities that are **always refused** by this agent is
documented in
[`src/brown_agents/agents/adversary_emulator.py`](src/brown_agents/agents/adversary_emulator.py).

## CLI

```bash
# Inventory and manifest
brage agents list

# Suite-level assessment (operation -> recommended agents + tools)
brage agents suite assess --operation osint
brage agents suite assess --operation purple
brage agents suite assess --operation ckc
brage agents suite assess --operation audit

# Single-agent / suite invocation (dry-run by default for new flows)
brage run kill_chain_analyst --task '{"phase":"reconnaissance","target":"lab.example.internal"}' --dry-run
brage run purple_operator    --task '{"technique_ids":["T1059.001"]}' --dry-run
brage run adversary_emulator --task '{"technique_ids":["T1204"]}'     --dry-run
brage run audit_writer       --task '{"title":"Q2 audit","audience":"audit"}' --dry-run
brage run notification_coordinator --task '{"to":"soc@example.internal","subject":"alert"}' --dry-run
brage run workflow_scheduler --task '{"agent":"triage","cron":"0 6 * * *"}' --dry-run
brage run reassessment_planner --task '{"system":"crm","case_id":"C-001","cadence_days":90}' --dry-run
brage run retake_planner     --task '{"service":"crm","controls":["AC-2","AU-2"]}' --dry-run
```

## Adding an agent

See [`docs/user-guides/creating-a-new-agent.md`](docs/user-guides/creating-a-new-agent.md)
and the manifest-driven loader in
[`src/brown_agents/agents/manifest.py`](src/brown_agents/agents/manifest.py).
