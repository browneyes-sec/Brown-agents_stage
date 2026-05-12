# Getting Started

This guide walks you from a fresh clone to a passing test run, then to a first defensive agent invocation. *Una versión bilingüe está disponible al final.*

---

## Prerequisites

- Python 3.11 or newer
- `pip` (or `uv` / `pipx` — your choice)
- (Optional) ChromaDB if you want real persistence: install via the `[chroma]` extra.
- (Optional) An OpenRouter API key if you want live LLM calls.

## 1. Clone and install

```bash
git clone <your-fork-or-this-repo> brown-agents_stage
cd brown-agents_stage
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,yaml]"
```

Optional extras:

| Extra | Adds |
|---|---|
| `[chroma]` | `chromadb` for real vector persistence |
| `[http]` | `httpx` for live OpenRouter calls |
| `[embeddings]` | `sentence-transformers` for embedding generation |
| `[all]` | everything above |

## 2. Configure the environment

```bash
cp .env.example .env
# Edit .env, but DO NOT commit it. See docs/user-guides/configuring-secrets.md.
```

Minimum to get useful behavior:

```dotenv
BROWN_AGENTS_ENV=dev
BROWN_AGENTS_TENANT=local
AUDIT_LOG_PATH=./audit.log
# Optional (only if you want live LLM):
# OPENROUTER_API_KEY=<your-openrouter-key>
```

> **Never** paste your real key into a chat, a commit, or a screenshot. The repo's `.gitignore` excludes `.env` and `audit.log`, but YOU are still responsible for not pasting secrets into files that are tracked.

## 3. Verify the install

```bash
python -m compileall -q src tests
python -m pytest -q
ruff check src tests
```

All three should succeed with **no network access required**.

## 4. Run an agent (offline)

```bash
python -m cli.bagents hunt --technique T1059.001 --case C-LOCAL-001
```

This calls into the framework via the `OpenClawAdapter` → falls back to `LocalPlanner` (offline-friendly) → invokes `threat_hunter`. The result is a structured `HuntPlan` printed as JSON. An audit event is written to `./audit.log`.

## 5. Where to go next

- Add real persistence: install `[chroma]` and set `CHROMA_PERSIST_DIR=./.chroma`.
- Wire a live LLM: install `[http]` and set `OPENROUTER_API_KEY` in your environment (not in the repo).
- Add your own agent: see [`creating-a-new-agent.md`](creating-a-new-agent.md).
- Understand the safety model: see [`../audits/security-checklist.md`](../audits/security-checklist.md) and [`../context-engineering/06-red-team-governance.md`](../context-engineering/06-red-team-governance.md).

---

## Resumen en español (rápido)

1. Python 3.11+, `pip install -e ".[dev,yaml]"`.
2. `cp .env.example .env` y editar. **Nunca subir secretos al repositorio.**
3. Validar offline: `pytest`, `ruff check`, `compileall`.
4. Probar un agente sin conexión: `python -m cli.bagents hunt --technique T1059.001`.
5. Para nuevos agentes ver [`creating-a-new-agent.md`](creating-a-new-agent.md). Para seguridad y alcance ver [`../audits/security-checklist.md`](../audits/security-checklist.md).
