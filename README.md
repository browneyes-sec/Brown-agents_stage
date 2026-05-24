# Brown-agents_stage

Defensive cybersecurity **Multi-Agent Framework (MAF)** for threat hunting, detection engineering, incident triage, OSINT-safe enrichment, report generation, and authorized red-team simulation.

> This project is **defensive-first**. Do not use it for offensive automation, evasion engineering, mass operations, or work against assets you don't own or have written authorization to test. See [`docs/context-engineering/06-red-team-governance.md`](docs/context-engineering/06-red-team-governance.md).

## Stack

- **Python 3.11+**
- **OpenClaw** — orchestrator (adapter; local planner fallback when unavailable)
- **OpenRouter** — primary LLM access; **OpenClaw** can also route models
- **ChromaDB** — persistent vector memory (in-memory stub when not installed)

## Quick start

```bash
git clone <repo> brown-agents_stage
cd brown-agents_stage
cp .env.example .env                      # then populate
pip install -e ".[dev,yaml]"              # core + dev. Add: [chroma], [http], [embeddings]
pytest -q                                 # offline tests must pass
python -m compileall -q src tests         # syntax sanity
```

## Documentation

Start here:

1. [`architecture.md`](architecture.md) — root architecture entrypoint
2. [`CLAUDE.md`](CLAUDE.md) — coding agent / contributor context
3. [`agents.md`](agents.md) — top-level agent inventory (incl. purple / CKC)
4. [`skills.md`](skills.md) — Vercel-style skills (CLI surface + inventory)
5. [`docs/cyberKillchain.md`](docs/cyberKillchain.md) — defensive 8-phase Cyber Kill Chain
6. [`docs/user-guides/getting-started.md`](docs/user-guides/getting-started.md)
7. [`docs/cli.md`](docs/cli.md) and [`cli/readme.md`](cli/readme.md) — CLI architecture + commands
8. [`docs/context-engineering/`](docs/context-engineering/) — deep dives on architecture, agents, context packets, memory, LLM routing, red-team governance
9. [`docs/adr/`](docs/adr/) — Architecture Decision Records (latest: ADR-0005 skills + CKC)
10. [`docs/audits/`](docs/audits/) — security/safety checklist + audit-log format

## Layout

```
architecture.md          # root architecture entrypoint
CLAUDE.md                # coding-agent context
src/brown_agents/        # framework
  config.py              # env-driven settings
  errors.py              # typed exceptions
  llm/                   # provider abstraction + OpenRouter client
  memory/                # ChromaDB wrapper + schema
  agents/                # base, manifests, threat_hunter, detection_engineer, ...
  orchestrator/          # OpenClaw adapter + LocalPlanner
  governance/            # RedTeamScope + AuditLog
  manifests/             # YAML agent manifests
cli/                     # operator CLI surface
  bagents.py             # python -m cli.bagents <cmd>
  tools/                 # read-only operator utilities
  pro/                   # advanced / scope-gated workflows
docs/
  cli.md                 # CLI architecture
  context-engineering/   # MAF context-engineering framework
  adr/                   # Architecture Decision Records
  audits/                # security checklist + audit-log format + sample
  user-guides/           # getting-started, secrets, creating an agent
tests/                   # offline unit tests
```

## Responsible use

Brown-agents_stage is a defensive tool. Operators must:

- Restrict any red-team-adjacent usage to **scoped, authorized** engagements (see `RedTeamScope`).
- Treat the always-blocked TTP list (`ALWAYS_BLOCKED_TTPS`) as non-negotiable.
- Never persist real credentials, unredacted PII, or `tlp:red` artifacts without an explicit retention policy.
