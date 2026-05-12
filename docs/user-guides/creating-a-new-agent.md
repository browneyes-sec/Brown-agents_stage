# Creating a New Defensive Agent

This guide walks through adding a new agent that fits the MAF's manifest-driven, safety-gated pattern.

## 0. Decide the safety profile

| Profile | When to use |
|---|---|
| `defensive` | Your agent assists analysts and never produces offensive artifacts. No scope token required. |
| `redteam-scoped` | Your agent touches adversary-emulation material. **Requires** `RedTeamScope.check` on every task, and a valid scope file. |

If you are unsure, choose `defensive`. Promoting later is a small change. Demoting later is impossible without re-review.

## 1. Write the manifest

Create `src/brown_agents/manifests/<name>.yaml`:

```yaml
name: ioc_enricher
role: Enrich IOCs against public, license-clean sources.
description: >
  Looks up IPs, domains, hashes against public threat-intel feeds.
  No active scanning. No third-party paid feeds with offensive ToS.
safety_profile: defensive
allowed_tools:
  - memory_retriever
  - public_ioc_lookup
memory_collections:
  - threat_intel
model_preference:
  - anthropic/claude-opus-4
prompt_template_path: null
```

## 2. Implement the agent

Create `src/brown_agents/agents/<name>.py` and subclass `BaseAgent`:

```python
"""ioc_enricher: defensive IOC enrichment against public sources."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket


class IocEnricher(BaseAgent):
    name = "ioc_enricher"
    role = "Enrich IOCs against public, license-clean sources."
    safety_profile = "defensive"
    allowed_tools = ["memory_retriever", "public_ioc_lookup"]
    memory_collections = ["threat_intel"]

    def run(self, packet: ContextPacket) -> AgentResult:
        iocs = packet.task.payload.get("iocs", [])
        if not iocs:
            return self.refuse(packet, "no iocs provided")

        # ... call your read-only lookup tool here, never an active scanner ...
        enrichment = [{"ioc": i, "reputation": "unknown", "sources": []} for i in iocs]

        return self.ok(packet, {"enrichment": enrichment})
```

> Keep `run()` deterministic where possible. If it calls an LLM, do it through `self.llm_router.complete(...)` and use `response_format="json"` with a strict schema.

## 3. Register the agent

Edit `src/brown_agents/agents/__init__.py`:

```python
from .ioc_enricher import IocEnricher
...
AGENT_REGISTRY = {
    ...
    "ioc_enricher": IocEnricher,
}
```

## 4. Add tests

Create `tests/test_agent_ioc_enricher.py`. Cover:

- **Happy path** (returns enrichment).
- **Refusal path** (missing inputs).
- **Audit emission** (look for `agent.ok` / `agent.refused` in the audit log).
- **Memory interaction** if the agent reads/writes (use the offline `ChromaMemoryClient`).
- **Scope-denied path** if you chose `redteam-scoped`.

Tests must not require network or live API keys.

## 5. If `safety_profile: redteam-scoped`

Before any tool / LLM call, do:

```python
from ..governance.scope import load_scope_from_file
from ..config import load_settings
from ..errors import BlockedAction, ScopeDenied

def run(self, packet: ContextPacket) -> AgentResult:
    settings = load_settings()
    if not settings.governance.redteam_scope_file:
        return self.refuse(packet, "no RedTeamScope file configured")
    scope = load_scope_from_file(settings.governance.redteam_scope_file)

    try:
        token = scope.check(
            target_keys=packet.task.target_keys,
            ttps=packet.task.technique_ids,
        )
    except (ScopeDenied, BlockedAction) as e:
        return self.refuse(packet, str(e), alternative="Produce a detection counterpart instead.")
    # ... proceed using `token` ...
```

## 6. Add docs

- Add a row to `docs/context-engineering/02-agent-taxonomy.md` describing your agent.
- If the agent introduces a new external dependency or relaxes anything, write an ADR under `docs/adr/`.

## 7. Run the checks

```bash
python -m compileall -q src tests
python -m pytest -q
ruff check src tests
```

All three should pass. If you added a heavy dep, gate it via an optional extra in `pyproject.toml` and lazy-import it inside functions — keep the core import surface clean.

---

*Versión rápida en español: copia el manifest, hereda de `BaseAgent`, regístralo en `AGENT_REGISTRY`, añade pruebas offline, y si toca red-team usa `RedTeamScope.check`.*
