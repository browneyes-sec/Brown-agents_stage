# Tools and Probes

Tools are the smallest unit of composable action in Brown-agents_stage. They
wrap OSINT enrichment, validation planners, MCP calls, and management
operations behind a stable LangChain-style protocol so they can be:

- listed by `brage tools list`,
- planned by `brage tools plan <name> --target <t>`,
- exposed over MCP (`brage mcp manifest`), and
- composed by agents inside a suite.

## Safety classes

Every tool declares one of:

| Class | Meaning |
|---|---|
| `passive` | Never sends traffic to the target. Read-only OSINT or local management. |
| `active_dry_run` | Would produce traffic if executed; this scaffold returns plans only. |
| `active_authorized` | Reserved for future live execution. Requires a scope token and approval. |

## Tool protocol

```python
class BaseTool(abc.ABC):
    name: str
    category: ToolCategory  # osint | validation | management | mcp | memory | report
    description: str
    safety_class: ToolSafetyClass
    requires_scope: bool
    references: list[str]

    def plan(self, params, packet) -> ToolPlan: ...
    def invoke(self, params, packet) -> ToolResult:
        # default: plan-only
```

`ToolPlan` carries `commands`, `rationale`, `references`, `safety_notes`.
`ToolResult` adds status, output, sources, and the safety class.

## Shipped tools

### OSINT (passive)

| Name | Purpose |
|---|---|
| `attack_lookup` | MITRE ATT&CK technique metadata |
| `theharvester` | Subdomain/email enumeration via public sources |
| `spiderfoot` | OSINT correlation (passive modules only) |
| `shodan_lookup` | Read-only host lookup |
| `censys_lookup` | Read-only search of indexed hosts/certs |
| `securitytrails_lookup` | Historical DNS/subdomains |
| `builtwith_lookup` | Web technology fingerprint |
| `whois_lookup` | Domain/IP registration metadata |
| `virustotal_lookup` | Reputation for hash/url/domain/ip |
| `hibp_check` | Breach exposure check for owned identities |
| `cve_lookup` | NVD CVE metadata |

### Validation (active_dry_run, scope-gated)

| Name | Purpose | Forbidden flags (enforced by design) |
|---|---|---|
| `nmap_planner` | Surface inventory | NSE vuln/exploit/brute/intrusive scripts |
| `zap_baseline` | Passive web scan | Active spider/attack mode |
| `nikto_baseline` | Misconfig checks | Intrusive tunings (`Tuning 6` excludes DoS/brute) |
| `ffuf_planner` | Content discovery | High concurrency / login endpoints |
| `sqlmap_planner` | SQL injection detection | `--dump*`, `--os-shell`, `--os-pwn`, `--passwords`, `--tamper`, evasion |

These never run live in this scaffold; `brage tools plan` always returns
the plan. Live execution is intentionally an analyst's manual step under
their own credentials and scope authorization.

### Management

| Name | Purpose |
|---|---|
| `scope_validate` | Validate RedTeamScope (expiry + always-blocked TTP leaks) |
| `manifest_dump` | Dump agent manifests |
| `audit_tail` | Filter the JSONL audit log |
| `memory_query` | Read-only ChromaDB query |

## CLI usage

```bash
brage tools list
brage tools list --category osint
brage tools plan whois_lookup --target example.internal
brage tools plan nmap_planner --target 10.42.0.0/24 --param rate=polite
brage tools plan sqlmap_planner --target https://lab.example.internal/login
```

Every `tools plan` call emits a DTP packet that is also returned in the JSON
output so consumers can re-validate locally or feed it back to the suite
runner.

## Adding a new tool

1. Add a subclass of `BaseTool` in
   `src/brown_agents/tools/<category>.py`.
2. Set `safety_class` honestly. If you are unsure, choose the *more*
   restrictive class.
3. If the tool's planned commands would change live state, set
   `requires_scope = True` and `safety_class = "active_dry_run"`.
4. Add it to `register_default_tools(...)` in `tools/registry.py`.
5. Add a test asserting the plan shape and that no forbidden flags appear
   in the rendered commands.
6. Update this file and the suite that should pick the tool up.

## What you will not find here

- One-click exploit chains.
- Credential dumpers / password sprayers.
- Persistence implants (cron, systemd, registry, LSASS, etc.).
- AV/EDR evasion tooling.
- Mass scanning helpers (defaults are polite + scope-gated).
