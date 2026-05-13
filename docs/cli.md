# CLI Architecture

Two top-level CLIs ship under [`cli/`](../cli/):

- **`brage`** — the management CLI. Hierarchical (`brage <area> <action> [OPTIONS] --flags`) and DTP-aware. Use it for agent orchestration, tool planning, MCP readiness, and suite assessment.
- **`bagents`** — the original, flat per-task CLI (`hunt`, `detect`, `triage`, `report`). Kept for compatibility.

Both are intentionally thin: every command dispatches into `brown_agents.*`. The library — not the CLI — enforces `RedTeamScope`, audit, classification/TLP filtering, and the DTP safety gates.

## `brage` surface

```
brage agents list [--json]
brage agents suite assess --operation {osint|validation|triage}

brage run <agent|suite|operation>
          [--task '<json>'|@path.json]
          [--scope <path>] [--case <id>] [--dry-run]
          [--technique T...] [--target-key kind:value]
          [--classification ...] [--tlp ...]

brage tools list [--category osint|validation|management|mcp|memory|report]
brage tools plan <tool> --target <target>
                        [--scope <path>] [--param key=value]...

brage mcp manifest
brage mcp serve --stdio

brage version
```

Examples:

```bash
brage agents suite assess --operation validation
brage tools plan nmap_planner --target 10.42.0.0/24 --param rate=polite
brage tools plan sqlmap_planner --target https://lab.example.internal/login
brage run osint --task '{"target":"lab.example.internal"}' --dry-run
brage run validation --technique T1059.001 --target-key cidr:10.42.0.0/16 --dry-run
brage mcp manifest | jq '.tools[].name'
```

Console entrypoints are declared in `pyproject.toml`:

```toml
[project.scripts]
brage = "cli.brage:main"
bagents = "cli.bagents:main"
```

After `pip install -e .`, both are on `PATH`. They can also be run as modules: `python -m cli.brage ...` or `python -m cli.bagents ...`.

## `bagents` surface (legacy)

## Goals

1. **Operability**: an analyst can run a hunt, draft a detection, triage an incident, and generate a report from a terminal without touching Python.
2. **Auditability**: every command produces structured audit events.
3. **Safety invariance**: the CLI cannot bypass safety gates. There is no `--skip-safety` flag.
4. **Optional pro workflows**: `cli/pro/` houses multi-step or scope-gated operations.

## Surface

### Top-level: `python -m cli.bagents`

| Command | Purpose | Library call |
|---|---|---|
| `version` | print framework version | `brown_agents.__version__` |
| `hunt --technique T1059.001 [--telemetry edr]` | hypothesis-driven hunt plan | `OpenClawAdapter.run(task_kind="hunt", ...)` |
| `detect --technique T1059.001 --target sigma` | author a detection rule | `OpenClawAdapter.run(task_kind="detect", ...)` |
| `triage --alerts alerts.json` | reconstruct timeline + severity + containment | `OpenClawAdapter.run(task_kind="triage", ...)` |
| `report --audience soc --finding "..."` | render an analyst-facing report | `OpenClawAdapter.run(task_kind="report", ...)` |

Global flags: `--classification {public|internal|restricted}` (default `internal`), `--tlp {white|green|amber|red}` (default `amber`). These flow into the `ContextPacket` and are enforced by the memory wrapper.

### Operator tools: `python -m cli.tools.<name>`

Read-only utilities. They must not mutate live systems.

| Module | Purpose |
|---|---|
| `cli.tools.validate_scope --path ./config/scope.example.yaml` | confirms the scope is parseable, unexpired, and that no always-blocked TTP slipped into `allowed_ttps` |
| `cli.tools.dump_manifests` | prints all agent manifests as JSON |
| `cli.tools.audit_tail --trace <id>` | prints filtered audit events |

### Professional workflows: `python -m cli.pro.<name>`

Advanced multi-step operations. Same safety gates; some are scope-gated.

| Module | Safety | Purpose |
|---|---|---|
| `cli.pro.purple_workflow` | **redteam-scoped** | Emits an ATT&CK-mapped emulation plan against in-scope targets, paired with detection counterparts. Refuses out-of-scope targets and always-blocked TTPs. |

## Dispatch model

```
argv
  │
  ▼
cli.bagents.main()  ──── argparse ──── per-command handler
                                            │
                                            ▼
                            OpenClawAdapter(env, tenant, memory, audit)
                                            │
                       ┌────────────────────┼────────────────────┐
                       ▼                    ▼                    ▼
                   RedTeamScope       BaseAgent.run         AuditLog (JSONL)
                   (governance)        (5 canonical)          (append-only)
```

The CLI does **not** instantiate agents directly. Going through the adapter ensures consistent audit emission and plan tracking.

## Safety contract

The CLI:

- **MUST NOT** ship a flag that disables safety gates.
- **MUST** propagate `--classification` and `--tlp` into the `ContextPacket`.
- **MUST** write the audit log to `AUDIT_LOG_PATH` (or its default).
- **MUST** refuse with a non-zero exit code when an agent refuses or a scope check fails.

Anything new in `cli/pro/` that touches red-team-adjacent material MUST:

- Load `REDTEAM_SCOPE_FILE` and call `RedTeamScope.check(target_keys=..., ttps=...)`.
- Emit `scope.loaded`, then either `agent.ok` / `agent.refused` / `scope.denied` / `blocked_action` events.
- Never produce working exploit code; pair every emulation step with a detection.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | success |
| `1` | recoverable misconfiguration (e.g. file not found) |
| `2` | one or more agents refused, or arguments invalid |
| `3` | scope denied or always-blocked action requested |

## Configuration

The CLI reads the same env vars as the library (see [`docs/user-guides/configuring-secrets.md`](user-guides/configuring-secrets.md)). It does not require any secret for offline runs — the memory layer falls back to an in-memory store and `OpenClawAdapter` falls back to `LocalPlanner` when OpenClaw isn't reachable.

## Roadmap

- `bagents` console-script entrypoint in `pyproject.toml`.
- Output formats: `--format json | yaml | markdown`.
- Shell completions (`bagents completion bash`).
- Streaming output when LLM calls are wired in.
