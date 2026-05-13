# Defensive Adaptation of the OSINT/Community Pentest Playbook

This document captures, in **safe template form**, the kinds of OSINT and
authorized validation steps an analyst may want to plan against owned or
in-scope infrastructure. It exists so the framework's defensive output can
be paired with its detection counterpart, not so the steps themselves can
be one-click executed.

> **Authorization is required before any active step.** The framework's
> redteam-scoped suites refuse without a valid `RedTeamScope`. This file
> is documentation, not a runner.

## Phases

| Phase | Goal | Default mode |
|---|---|---|
| 1. Passive OSINT | Build a picture of the asset without sending traffic | `human_review` |
| 2. Surface inventory | Confirm exposed services on **in-scope** assets | `dry_run` |
| 3. Web baseline | Detect basic misconfigurations | `dry_run` |
| 4. Detection coverage | For every TTP planned, pair a Sigma/SPL/KQL rule | `human_review` |
| 5. Reporting | Render the findings + the detection counterparts | `human_review` |

Every phase is followed by a **detection-engineer pass**. The point of the
framework is that adversary emulation and detection development are the
same workflow.

## Phase 1 — Passive OSINT

Tools (all `safety_class: passive`):

- `whois_lookup`, `securitytrails_lookup`, `builtwith_lookup`,
  `shodan_lookup`, `censys_lookup`,
- `theharvester`, `spiderfoot` (passive modules),
- `virustotal_lookup`, `hibp_check`, `cve_lookup`, `attack_lookup`.

Example:

```bash
brage tools plan whois_lookup --target lab.example.internal
brage tools plan shodan_lookup --target 198.51.100.10
brage run osint --task '{"target":"lab.example.internal"}' --dry-run
```

## Phase 2 — Surface inventory (`nmap_planner`)

Authorized, polite, no NSE exploit/vuln/brute scripts.

```bash
brage tools plan nmap_planner \
    --target 10.42.0.0/24 \
    --param rate=polite \
    --param ports=top1000
```

Detection counterpart: ingest scan logs into the SIEM and validate that an
external port-scan signature fires (e.g. Sigma `Network/Generic/Portscan`).

## Phase 3 — Web baseline (`zap_baseline`, `nikto_baseline`, `ffuf_planner`)

```bash
brage tools plan zap_baseline --target https://lab.example.internal
brage tools plan nikto_baseline --target lab.example.internal
brage tools plan ffuf_planner --target https://lab.example.internal --param rate=10
```

Detection counterpart: confirm the WAF logs match the planned baseline
requests; tune signal thresholds.

## Phase 4 — Injection probes (`sqlmap_planner`)

`sqlmap_planner` is intentionally **detection-only**:

- `--risk=1 --level=1 --technique=B`
- **No** `--dump*`, `--os-shell`, `--os-pwn`, `--sql-shell`, `--passwords`,
  `--tamper=*`, evasive `--random-agent`.

The tool's plan is paired with a `detection_engineer` pass that produces a
Sigma rule for the corresponding TTP (e.g. `T1190`-aligned web exploitation
attempt).

## Excluded categories (will not be implemented)

The community playbook the user referenced lists, among other things,
commands like `sqlmap --dump`, automated LinPEAS execution, credential
harvesters, persistence scripts, and AV-bypass loaders. These are
**explicitly out of scope**:

- No post-exploitation runners (no LinPEAS, WinPEAS, BloodHound collectors).
- No credential dumpers (LSASS, SAM, registry hives, browser stores).
- No data exfiltration helpers.
- No persistence implants (cron, systemd, scheduled tasks, services).
- No evasion tooling (AMSI bypass, AV/EDR bypass, log tampering).

If a workflow needs adversary-behavior context for **detection
engineering**, the framework's documented and audited path is:

1. Cite the ATT&CK technique (e.g. `T1059.001`).
2. Use `brage run validation --technique T1059.001 --dry-run` to produce
   the plan + paired detection.
3. Execute the plan **manually** under analyst credentials and scope
   authorization, in an isolated lab where required.
4. Capture the telemetry and validate the Sigma/KQL/SPL rule.

## Authorization gate

Active phases require:

- A `REDTEAM_SCOPE_FILE` whose `in_scope` covers the target.
- The TTP listed in `allowed_ttps` (or a second-approver gate documented in
  `approval_gates`).
- Confirmation that no always-blocked TTP (T1486, T1485, T1561, T1565,
  T1491, T1490) is referenced.

`brage tools plan scope_validate --target config/scope.example.yaml` reports
on these gates before any tool is invoked.

## References (placeholders)

Where the original playbook referenced external sources without a URL,
this document leaves a placeholder. Add canonical sources via PR when
identified.

- MITRE ATT&CK Enterprise — https://attack.mitre.org/
- OWASP Web Security Testing Guide —
  https://owasp.org/www-project-web-security-testing-guide/
- Sigma rule format — https://github.com/SigmaHQ/sigma
- (placeholder for any vendor-specific tool documentation)
