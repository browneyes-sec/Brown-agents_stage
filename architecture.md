# Architecture — Brown-agents_stage (root entrypoint)

This is the high-level entrypoint for the **Brown-agents_stage** defensive cybersecurity Multi-Agent Framework (MAF). It links to the deeper context-engineering docs, ADRs, audits, user guides, and CLI documentation.

> **Defensive-first.** This system is for authorized cybersecurity research, defensive threat hunting, detection engineering, incident triage, and **scoped** adversary emulation. Offensive automation, evasion engineering, credential theft, persistence, mass operations, and destructive payloads are out of scope. See [`docs/context-engineering/06-red-team-governance.md`](docs/context-engineering/06-red-team-governance.md).

---

## 1. One-page system view

```
                     ┌────────────────────────────┐
                     │   Human Analyst / SOC UI   │
                     │   or `bagents` CLI         │
                     └─────────────┬──────────────┘
                                   │  task + scope
                                   ▼
                     ┌────────────────────────────┐
                     │  Orchestrator              │
                     │  OpenClawAdapter           │
                     │   ├─ OpenClaw (if avail.)  │
                     │   └─ LocalPlanner (fallbk) │
                     └─────────────┬──────────────┘
                                   │  ContextPacket
            ┌──────────┬───────────┼───────────┬──────────┐
            ▼          ▼           ▼           ▼          ▼
        threat_   detection_  incident_   report_    memory_
        hunter    engineer    triage      writer     retriever
            └──────────┴───────────┴───────────┴──────────┘
                              │       │              │
                              ▼       ▼              ▼
                       ┌──────────┐ ┌───────────┐ ┌──────────────┐
                       │ Govern.  │ │ LLM       │ │ ChromaDB     │
                       │ scope +  │ │ Router    │ │ collections  │
                       │ audit    │ │  ├ OpenRtr│ │ (tenant/env/ │
                       │          │ │  └ OpenClw│ │  purpose)    │
                       └──────────┘ └───────────┘ └──────────────┘
```

---

## 2. Components (what / why / where)

| Component | Purpose | Where |
|---|---|---|
| **OpenClaw orchestrator** | Decomposes tasks, routes to agents, manages handoff/retry/audit. Falls back to `LocalPlanner` when OpenClaw is unreachable so the system stays usable offline. | [`src/brown_agents/orchestrator/`](src/brown_agents/orchestrator/) — ADR [`0001`](docs/adr/0001-openclaw-orchestrator.md) |
| **OpenRouter provider** | Primary LLM access; routes per-request by capability, cost-tier, fallback chain. Never silently substitutes a stub on exhaustion — raises `ProviderUnavailable`. | [`src/brown_agents/llm/`](src/brown_agents/llm/) — ADR [`0003`](docs/adr/0003-openrouter-provider-abstraction.md) |
| **ChromaDB memory** | Persistent vector store. Collections namespaced `<env>__<tenant>__<purpose>`. Enforces metadata schema, classification/TLP, retention. | [`src/brown_agents/memory/`](src/brown_agents/memory/) — ADR [`0002`](docs/adr/0002-chromadb-memory-layer.md) |
| **Governance** | `RedTeamScope` authorization gate + always-blocked TTPs + append-only audit log. | [`src/brown_agents/governance/`](src/brown_agents/governance/) — ADR [`0004`](docs/adr/0004-defensive-governance-guardrails.md) |
| **Agents** | Manifest-driven; each subclasses `BaseAgent`. Shipping defensive set: `threat_hunter`, `detection_engineer`, `incident_triage`, `report_writer`, `memory_retriever`. | [`src/brown_agents/agents/`](src/brown_agents/agents/) |
| **CLI (`bagents`)** | Local CLI for analysts and a `pro` subcommand area for advanced operations. Same safety gates as the library. | [`cli/`](cli/), [`docs/cli.md`](docs/cli.md) |

---

## 3. Documentation map

- **Context engineering** (deep dives):
  - [`docs/context-engineering/00-overview.md`](docs/context-engineering/00-overview.md)
  - [`docs/context-engineering/01-architecture.md`](docs/context-engineering/01-architecture.md)
  - [`docs/context-engineering/02-agent-taxonomy.md`](docs/context-engineering/02-agent-taxonomy.md)
  - [`docs/context-engineering/03-context-packets.md`](docs/context-engineering/03-context-packets.md)
  - [`docs/context-engineering/04-memory-chromadb.md`](docs/context-engineering/04-memory-chromadb.md)
  - [`docs/context-engineering/05-llm-providers.md`](docs/context-engineering/05-llm-providers.md)
  - [`docs/context-engineering/06-red-team-governance.md`](docs/context-engineering/06-red-team-governance.md)
- **Architecture Decision Records**:
  - [`docs/adr/0001-openclaw-orchestrator.md`](docs/adr/0001-openclaw-orchestrator.md)
  - [`docs/adr/0002-chromadb-memory-layer.md`](docs/adr/0002-chromadb-memory-layer.md)
  - [`docs/adr/0003-openrouter-provider-abstraction.md`](docs/adr/0003-openrouter-provider-abstraction.md)
  - [`docs/adr/0004-defensive-governance-guardrails.md`](docs/adr/0004-defensive-governance-guardrails.md)
- **Audits**:
  - [`docs/audits/README.md`](docs/audits/README.md)
  - [`docs/audits/security-checklist.md`](docs/audits/security-checklist.md)
  - [`docs/audits/audit-log-format.md`](docs/audits/audit-log-format.md)
  - [`docs/audits/sample-run.jsonl`](docs/audits/sample-run.jsonl)
- **User guides**:
  - [`docs/user-guides/getting-started.md`](docs/user-guides/getting-started.md)
  - [`docs/user-guides/configuring-secrets.md`](docs/user-guides/configuring-secrets.md)
  - [`docs/user-guides/creating-a-new-agent.md`](docs/user-guides/creating-a-new-agent.md)
- **CLI**:
  - [`docs/cli.md`](docs/cli.md)
  - [`cli/readme.md`](cli/readme.md)

---

## 4. Safety boundaries (recap)

- Always-blocked TTPs (regardless of scope): T1486, T1485, T1561, T1565, T1491, T1490.
- Red-team-adjacent work requires a valid signed `RedTeamScope` — see ADR 0004.
- No real credentials, unredacted PII, or `tlp:red` artifacts may be persisted without an explicit retention policy.
- The CLI's `pro` area inherits the same gates as the library; there is no "skip safety" flag.

---

## 5. Where to go next

- New to the repo? → [`docs/user-guides/getting-started.md`](docs/user-guides/getting-started.md)
- Building an agent? → [`docs/user-guides/creating-a-new-agent.md`](docs/user-guides/creating-a-new-agent.md)
- Operating it? → [`docs/cli.md`](docs/cli.md) and [`docs/management-layer.md`](docs/management-layer.md)
- Working with tasks/packets? → [`docs/dtp-spec.md`](docs/dtp-spec.md)
- Adding a tool / OSINT probe? → [`docs/tools-and-probes.md`](docs/tools-and-probes.md)
- MCP-readying a deployment? → [`docs/mcp-readiness.md`](docs/mcp-readiness.md)
- Adapting the OSINT/pentest playbook defensively? → [`docs/playbook-defensive-adaptation.md`](docs/playbook-defensive-adaptation.md)
- Reviewing safety? → [`docs/audits/security-checklist.md`](docs/audits/security-checklist.md) + [`docs/context-engineering/06-red-team-governance.md`](docs/context-engineering/06-red-team-governance.md)
- Authoring an ADR? → copy [`docs/adr/0001-openclaw-orchestrator.md`](docs/adr/0001-openclaw-orchestrator.md) as the template.
