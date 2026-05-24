# `cli/` — Brown-agents_stage CLI

This directory is the **CLI surface** for the framework. It is intentionally thin: every command dispatches into `brown_agents.*` so safety gates (`RedTeamScope`, audit log, classification/TLP) cannot be bypassed by the CLI.

## Layout

```
cli/
├── __init__.py
├── brage.py              # management CLI (agents/run/tools/mcp) — recommended
├── bagents.py            # legacy task CLI (hunt/detect/triage/report/version)
├── tools/                # small, read-only operator utilities
│   ├── __init__.py
│   ├── validate_scope.py # validate a RedTeamScope YAML
│   ├── dump_manifests.py # print loaded agent manifests
│   └── audit_tail.py     # filter the JSONL audit log
└── pro/                  # advanced / multi-step workflows (still safety-gated)
    ├── __init__.py
    └── purple_workflow.py # scope-gated purple-team workflow: emulation plan + paired detection
```

## Running

The CLI works without installation — modules are runnable directly:

```bash
python -m cli.bagents version
python -m cli.bagents hunt --technique T1059.001 --case C-LOCAL-001
python -m cli.bagents detect --technique T1059.001 --target sigma
python -m cli.bagents triage --alerts ./alerts.json
python -m cli.bagents report --audience exec --summary "..." --finding "..."

python -m cli.tools.validate_scope --path ./config/scope.example.yaml
python -m cli.tools.dump_manifests
python -m cli.tools.audit_tail --event agent.ok --limit 20

python -m cli.pro.purple_workflow \
    --technique T1059.001 \
    --target-key cidr:10.0.0.0/8 \
    --target sigma
```

If you have installed the package (`pip install -e .`), the same modules are available; we don't expose a console-script entrypoint yet to keep the package metadata minimal.

## Safety

- **No `--skip-safety` flag exists.** Do not add one. The CLI's only job is to translate arguments into a `task_kind` + payload and hand them to `OpenClawAdapter`; the adapter, agents, and governance layer enforce policy.
- `cli/pro/` workflows that touch red-team-adjacent material **must** load and validate a `RedTeamScope` before any action. `purple_workflow.py` is the reference implementation.
- All commands emit audit events. Use `python -m cli.tools.audit_tail` to inspect a run by `trace_id`.

## Pro workflows (`cli/pro/`)

This is the area to add multi-step or scope-gated operations:

- **Required**: load a scope, call `scope.check(target_keys=..., ttps=...)`, refuse on failure.
- **Required**: emit `scope.loaded` and either `agent.ok` / `agent.refused` / `scope.denied` / `blocked_action` audit events.
- **Forbidden**: any operation that produces working exploit code, performs active scanning outside scope, or relaxes the classification/TLP filter.

See [`docs/cli.md`](../docs/cli.md) for the broader CLI architecture and the safety contract.

## `brage` — extended surfaces

The `brage` CLI now also exposes the skills layer and Cyber Kill Chain mapping:

```bash
# Skills (Vercel-style)
brage skills list
brage skills validate notify.email --param to=soc@example.internal --param subject=alert
brage skills run report.pdf.audit --param title="Q2 audit" --param audience=audit
brage skills compose ckc.plan report.pdf.audit \
  --param ckc.plan:phase=reconnaissance --param ckc.plan:target=lab.example.internal

# Cyber Kill Chain
brage ckc phases
brage ckc plan --phase reconnaissance --target lab.example.internal --dry-run
brage ckc map  --operation purple

# Scheduler / notify / reports (dry-run only; no I/O)
brage workflows schedule --agent triage --cron "0 6 * * *"
brage notify email --to soc@example.internal --subject "test" --body "..." --dry-run
brage reports audit --format pdf --title "Q2 audit" --audience audit --dry-run

# New suites
brage agents suite assess --operation purple
brage agents suite assess --operation ckc
brage agents suite assess --operation audit
```

See [`/skills.md`](../skills.md), [`/agents.md`](../agents.md), and
[`docs/cyberKillchain.md`](../docs/cyberKillchain.md) for the full inventory.

## Roadmap

- Console-script entrypoint `bagents = cli.bagents:main` in `pyproject.toml`.
- `cli/pro/case_intake.py` — multi-agent workflow for triage → hunt → report from a single alert bundle.
- `cli/tools/sweep_memory.py` — runs `ChromaMemoryClient.sweep()` and reports deleted counts.
- Per-command shell completion.

---

*Versión corta en español: cada comando entra en la librería; la CLI no puede saltarse los guardarraíles. Los flujos de `cli/pro/` validan `RedTeamScope` antes de actuar y registran eventos en `audit.log`.*
