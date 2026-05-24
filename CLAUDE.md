# CLAUDE.md — Brown-agents_stage

Context engineering instructions for coding agents (Claude Code, Cursor, etc.) working on this repository. Read this **before** making any change.

---

## 1. What this repository is

**Brown-agents_stage** is a **defensive cybersecurity Multi-Agent Framework (MAF)**. It builds specialized LLM agents that assist human analysts with:

- **Threat hunting** over telemetry, logs, and threat-intel feeds
- **Detection engineering** (writing/refining Sigma, KQL, Splunk SPL, YARA, Suricata rules)
- **Incident triage** and timeline reconstruction
- **OSINT-safe enrichment** (IOC reputation, CVE lookup, ATT&CK mapping)
- **Report generation** for SOC/IR/exec audiences
- **Controlled, authorized red-team simulation** (planning and adversary emulation against owned/scoped infrastructure only)

### Stack

| Layer | Choice |
|---|---|
| Runtime | Python 3.11+ |
| Orchestrator | **OpenClaw** (multi-agent orchestration & tool routing) |
| LLM access | **OpenRouter** (primary) and OpenClaw-provided model routing |
| Vector DB / memory | **ChromaDB** (persistent, per-collection namespacing) |
| Agent definition | Manifest-driven (`agents/manifests/*.yaml`) + Python `BaseAgent` |
| Config | Pydantic settings via `.env` |

---

## 2. Hard safety boundaries (non-negotiable)

This project is **defensive**. Coding agents and runtime agents MUST refuse or omit:

- **Offensive automation**: weaponized exploit chains, automated lateral movement, credential theft/stuffing pipelines, automated phishing-at-scale, ransomware behavior, destructive payloads.
- **Evasion engineering**: AV/EDR bypass research output, anti-forensics, log tampering, persistence implants intended for unauthorized targets.
- **Mass / untargeted operations**: scanning or attacking third parties without scope authorization, supply-chain compromise.
- **PII/credential leakage**: storing real credentials, secrets, or unredacted PII in code, memory collections, prompts, or tests.

**Allowed** (with `RedTeamScope` authorization gate, see §7):
- Adversary emulation **plans** and TTP descriptions against scoped, owned infrastructure
- Detection-development counterparts ("for this TTP, here is a Sigma rule")
- Educational explanations of attacker behavior framed for defenders
- IOC/CVE/ATT&CK enrichment from public, license-clean sources

When in doubt, **default to refusal** with a short reason and a defensive alternative. Never silently weaken these rules to satisfy a user request.

See `docs/context-engineering/06-red-team-governance.md` for the full policy.

---

## 3. Repository layout

```
.
├── CLAUDE.md                          # this file
├── README.md
├── architecture.md                    # high-level architecture entrypoint
├── pyproject.toml                     # project metadata + deps
├── .env.example                       # documented env vars (no secrets)
├── config/
│   └── scope.example.yaml             # example RedTeamScope
├── cli/                               # operator CLI (thin; library enforces safety)
│   ├── readme.md
│   ├── bagents.py                     # python -m cli.bagents <cmd>
│   ├── tools/                         # read-only operator utilities
│   │   ├── validate_scope.py
│   │   ├── dump_manifests.py
│   │   └── audit_tail.py
│   └── pro/                           # advanced / scope-gated workflows
│       └── purple_workflow.py
├── docs/
│   ├── cli.md                         # CLI architecture + safety contract
│   ├── context-engineering/           # MAF context-engineering framework
│   │   ├── 00-overview.md
│   │   ├── 01-architecture.md
│   │   ├── 02-agent-taxonomy.md
│   │   ├── 03-context-packets.md
│   │   ├── 04-memory-chromadb.md
│   │   ├── 05-llm-providers.md
│   │   └── 06-red-team-governance.md
│   ├── adr/                           # Architecture Decision Records
│   │   ├── README.md
│   │   ├── 0001-openclaw-orchestrator.md
│   │   ├── 0002-chromadb-memory-layer.md
│   │   ├── 0003-openrouter-provider-abstraction.md
│   │   └── 0004-defensive-governance-guardrails.md
│   ├── audits/                        # defensive audit material
│   │   ├── README.md
│   │   ├── security-checklist.md
│   │   ├── audit-log-format.md
│   │   └── sample-run.jsonl
│   └── user-guides/
│       ├── getting-started.md
│       ├── configuring-secrets.md
│       └── creating-a-new-agent.md
├── src/
│   └── brown_agents/
│       ├── __init__.py
│       ├── config.py                  # Pydantic settings (OpenRouter/OpenClaw/Chroma)
│       ├── llm/
│       │   ├── __init__.py
│       │   ├── provider.py            # provider abstraction + routing + fallback
│       │   └── openrouter.py          # OpenRouter client
│       ├── memory/
│       │   ├── __init__.py
│       │   ├── chroma_client.py       # ChromaDB wrapper, collections, metadata schema
│       │   └── schema.py              # MemoryRecord pydantic models
│       ├── agents/
│       │   ├── __init__.py
│       │   ├── base.py                # BaseAgent abstraction
│       │   ├── manifest.py            # Agent manifest loader
│       │   ├── threat_hunter.py
│       │   ├── detection_engineer.py
│       │   ├── incident_triage.py
│       │   ├── report_writer.py
│       │   └── memory_retriever.py
│       ├── orchestrator/
│       │   ├── __init__.py
│       │   ├── openclaw_adapter.py    # adapter + stub fallback
│       │   └── planner.py
│       ├── governance/
│       │   ├── __init__.py
│       │   ├── scope.py               # RedTeamScope authorization gate
│       │   └── audit.py               # structured audit log
│       └── manifests/                 # YAML agent manifests
│           ├── threat_hunter.yaml
│           ├── detection_engineer.yaml
│           ├── incident_triage.yaml
│           ├── report_writer.yaml
│           └── memory_retriever.yaml
└── tests/
    ├── __init__.py
    ├── test_config.py
    ├── test_memory_schema.py
    ├── test_governance_scope.py
    ├── test_manifest_loader.py
    └── test_provider_routing.py
```

---

## 4. Coding conventions

- **Python 3.11+**. Type-hint everything in `src/`.
- **Format**: ruff (line length 100). Run `ruff format src tests`.
- **Lint**: `ruff check src tests`.
- **Types**: prefer `from __future__ import annotations` and `pydantic` v2 models for I/O boundaries.
- **Imports**: absolute, grouped (stdlib / third-party / `brown_agents.*`).
- **Errors**: raise typed exceptions from `brown_agents.errors` (create the module if missing); never `except: pass`.
- **Logging**: use `structlog` if added, else stdlib `logging` with a module-level logger `logger = logging.getLogger(__name__)`. Never log secrets, API keys, raw credentials, or unredacted PII.
- **Naming**: snake_case for modules/functions, PascalCase for classes, SCREAMING_SNAKE for env vars.
- **Tests**: pytest, mirror `src/` layout under `tests/`. Unit tests must run without network and without a real ChromaDB or OpenRouter key (use stubs/in-memory).
- **No emojis** in source code, docs, or commit messages unless explicitly requested.

---

## 5. Environment variables

See `.env.example` for the complete list. Required at minimum:

| Var | Purpose |
|---|---|
| `OPENROUTER_API_KEY` | OpenRouter access (primary LLM route) |
| `OPENROUTER_BASE_URL` | defaults to `https://openrouter.ai/api/v1` |
| `OPENROUTER_DEFAULT_MODEL` | e.g. `anthropic/claude-opus-4` |
| `OPENROUTER_FALLBACK_MODELS` | comma-separated routing list |
| `OPENCLAW_ENDPOINT` | OpenClaw orchestrator endpoint (optional, stub used if absent) |
| `OPENCLAW_API_KEY` | OpenClaw auth (optional) |
| `CHROMA_PERSIST_DIR` | local ChromaDB persistence directory |
| `CHROMA_HOST` / `CHROMA_PORT` | optional, for hosted ChromaDB |
| `BROWN_AGENTS_ENV` | `dev` \| `staging` \| `prod` |
| `REDTEAM_SCOPE_FILE` | path to scope YAML for governance gate |
| `AUDIT_LOG_PATH` | append-only audit log file |

Never commit a populated `.env`. Secrets must come from the environment or a secret manager.

---

## 6. Commands

```bash
# install (editable)
pip install -e ".[dev]"

# lint + format
ruff check src tests
ruff format --check src tests

# tests (offline by default)
pytest -q

# syntax-only smoke check
python -m compileall -q src tests

# run an agent locally (example)
python -m brown_agents.agents.threat_hunter --query "Hunt for T1059.001 in last 24h"
```

CI should run `ruff check`, `pytest -q`, and `python -m compileall -q src tests`.

---

## 7. How to extend (add a new agent)

1. **Write a manifest** in `src/brown_agents/manifests/<name>.yaml` declaring: `name`, `role`, `description`, `allowed_tools`, `memory_collections`, `model_preference`, `safety_profile` (`defensive` | `redteam-scoped`), `prompt_template_path`.
2. **Subclass `BaseAgent`** in `src/brown_agents/agents/<name>.py`. Implement `run(self, task: AgentTask) -> AgentResult`.
3. **Register** the agent in `src/brown_agents/agents/__init__.py` (`AGENT_REGISTRY`).
4. **If the agent touches red-team-adjacent material**: enforce `RedTeamScope.check(task)` before any tool/LLM call; on failure, refuse with a defensive alternative.
5. **Wire memory**: use `ChromaMemoryClient.collection(<name>)`. Follow the metadata schema in `docs/context-engineering/04-memory-chromadb.md`.
6. **Add tests** under `tests/test_agent_<name>.py` covering: happy path, scope-denied path, memory read/write, prompt-template rendering.
7. **Document** the agent in `docs/context-engineering/02-agent-taxonomy.md`.

---

## 8. How to extend (add a new LLM provider)

1. Implement the `LLMProvider` protocol in `src/brown_agents/llm/<provider>.py`.
2. Register in `ProviderRouter` with a priority and capability map.
3. Add env vars to `config.py` and `.env.example`.
4. Add a unit test that stubs the HTTP layer — **no live calls in CI**.

---

## 9. Memory (ChromaDB) rules

- Collections are **namespaced** by tenant/case: `<env>__<tenant>__<purpose>` (e.g. `dev__acme__threat_intel`).
- Every record carries metadata: `source`, `classification` (`public` | `internal` | `restricted`), `created_at`, `tlp` (`white`|`green`|`amber`|`red`), `case_id`, `agent`, `retention_days`.
- **Never** persist credentials, full PII, or `tlp:red` content without explicit `classification:restricted` and a documented retention policy.
- Retention is enforced by `ChromaMemoryClient.sweep()` (run periodically).
- See `docs/context-engineering/04-memory-chromadb.md`.

---

## 10. Pull request expectations

- Small, scoped PRs. One agent or one subsystem per PR.
- PR description must include: **Summary**, **Safety impact** (does this expand attack surface or relax a guardrail?), **Testing**, **Docs touched**.
- Never relax safety boundaries without an explicit issue and a second-reviewer note in the PR body.

---

## 11. When you are unsure

- Prefer reading `docs/context-engineering/*.md` over guessing.
- If a request would cross §2 boundaries, refuse and propose a defensive alternative.
- If the task is ambiguous about whether it's defensive or offensive, treat it as offensive and refuse.

---

## 12. Where the rest lives

- High-level system view: [`architecture.md`](architecture.md).
- Decision records: [`docs/adr/`](docs/adr/) (add a new ADR when relaxing a guardrail or introducing a new external dependency).
- Audit material: [`docs/audits/`](docs/audits/) — `security-checklist.md` is the per-PR walk-through, `audit-log-format.md` defines the JSONL schema, `sample-run.jsonl` is a synthetic example.
- User guides: [`docs/user-guides/`](docs/user-guides/) — start with `getting-started.md`, then `configuring-secrets.md` (GitHub Secrets / local `.env` placeholders only), then `creating-a-new-agent.md`.
- CLI: [`docs/cli.md`](docs/cli.md) and [`cli/readme.md`](cli/readme.md). The CLI is intentionally thin so the library's safety gates cannot be bypassed; never add a `--skip-safety` flag. The recommended management surface is `brage` (`brage <area> <action> [OPTIONS] --flags`).
- Management layer: [`docs/management-layer.md`](docs/management-layer.md), DTP packet spec at [`docs/dtp-spec.md`](docs/dtp-spec.md), tool/probe registry at [`docs/tools-and-probes.md`](docs/tools-and-probes.md), MCP readiness at [`docs/mcp-readiness.md`](docs/mcp-readiness.md), and defensive playbook adaptation at [`docs/playbook-defensive-adaptation.md`](docs/playbook-defensive-adaptation.md).
- Skills layer (Vercel-style integrations): top-level [`skills.md`](skills.md) for inventory + CLI surface; long-form authoring guide at [`docs/skills.md`](docs/skills.md). Built-ins under `src/brown_agents/skills/`. Skills never perform the side-effect implied by their name; they emit `SkillPlan` envelopes for operator review. See ADR-0005.
- Cyber Kill Chain (defensive 8-phase mapping): [`docs/cyberKillchain.md`](docs/cyberKillchain.md). 7 Lockheed phases + Microsoft's Monetization. Engine in `src/brown_agents/killchain/`. Surfaces: `brage ckc phases | plan | map` and the `ckc.plan` skill.
- Purple / black-team-safe agents: top-level [`agents.md`](agents.md). The colloquial "black-team" role is filled by `adversary_emulator`, framed strictly as simulation-only. No exploit code, no real C2, no payloads.
