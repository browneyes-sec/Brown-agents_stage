# Cyber Kill Chain — defensive mapping for Brown-agents

> Brown-agents adopts the Cyber Kill Chain strictly as a **defensive
> reference model**. Every offensive-looking phase below is reframed as
> detection coverage, control validation, and tabletop / lab simulation.
> Nothing in Brown-agents executes offensive actions.

## Model in use

Brown-agents uses an 8-phase model that combines:

- **Lockheed Martin** — the original 7-phase Cyber Kill Chain.
  Source: <https://www.lockheedmartin.com/en-us/capabilities/cyber/cyber-kill-chain.html>
- **Microsoft** — adds an 8th phase, *Monetization*, capturing how the
  adversary turns a breach into financial gain (ransomware, fraud, resale of
  access).
  Source: <https://www.microsoft.com/en-us/security/business/security-101/what-is-cyber-kill-chain>

> Lockheed original model = 7 phases (Reconnaissance ... Actions on
> Objectives). Microsoft expanded version = 8 phases adding Monetization.
> Both URLs above are the authoritative sources; the table below adopts the
> Microsoft 8-phase numbering for ergonomic CLI use.

## Per-phase defensive mapping

For every phase the engine
([`src/brown_agents/killchain/engine.py`](../src/brown_agents/killchain/engine.py))
exposes: allowed probes, required approvals, blocked actions, evidence
requirements, detection outputs, CLI commands, and references.

### 1. Reconnaissance (safe)
- **Defensive intent:** surface what is publicly exposed; detect targeted
  recon against our perimeter.
- **Allowed probes:** `theharvester`, `spiderfoot`, `shodan_lookup`,
  `censys_lookup`, `securitytrails_lookup`, `builtwith_lookup`,
  `whois_lookup`, `virustotal_lookup`.
- **Blocked:** scanning third-party assets without scope; harvesting
  breach-dump credentials.
- **Detection outputs:** Sigma rule for anomalous external scanning;
  perimeter drift report.
- **CLI:**
  ```bash
  brage tools plan theharvester --target <domain>
  brage tools plan spiderfoot   --target <domain>
  brage run osint --task '{"target":"<domain>"}' --dry-run
  ```

### 2. Weaponization (simulation-only)
- **Defensive intent:** Brown-agents **does NOT generate weaponized
  payloads.** Defensive output is detection logic for malicious-document
  patterns + lab-only tabletop emulation plans.
- **Blocked:** automated malware/payload generation, exploit chaining,
  obfuscation/packing, AV/EDR bypass research artifacts.
- **Detection outputs:** Sigma rule for malicious office macros; YARA rule
  template; sandbox detonation hypothesis (analyst-driven).
- **Approval gates:** `red-lead`, `blue-lead`.
- **CLI:**
  ```bash
  brage skills run purple.exercise --param technique_ids=T1204 --param scope=config/scope.example.yaml
  brage run detection_engineer --task '{"technique_ids":["T1204"]}' --dry-run
  ```

### 3. Delivery (scope-only)
- **Defensive intent:** validate email / web / USB control coverage; no real
  phishing or payload delivery is performed.
- **Allowed probes:** `zap_baseline` (lab, dry-run), `nikto_baseline` (lab,
  dry-run).
- **Blocked:** phishing campaigns against real users; payload drop onto any
  real endpoint.
- **CLI:**
  ```bash
  brage tools plan zap_baseline   --target <lab-url>
  brage tools plan nikto_baseline --target <lab-url>
  ```

### 4. Exploitation (simulation-only)
- **Defensive intent:** Brown-agents **does NOT exploit.** Output is paired
  detection logic + tabletop emulation.
- **Blocked:** exploit execution; shellcode / staging generation; memory
  corruption primitives.
- **Detection outputs:** Sigma rule mapped to specific CVE/technique; triage
  memo.
- **CLI:**
  ```bash
  brage tools plan cve_lookup --target CVE-XXXX-YYYY
  brage run detection_engineer --task '{"cve":"CVE-XXXX-YYYY"}' --dry-run
  ```

### 5. Installation (simulation-only)
- **Defensive intent:** Brown-agents **does NOT install persistence.**
  Output is persistence-detection hardening (autoruns, services, scheduled
  tasks).
- **Blocked:** install of any persistence mechanism; service hijacking;
  scheduled-task abuse.
- **Detection outputs:** Sigma pack for Windows persistence (T1547.*);
  systemd unit drift detector.
- **CLI:**
  ```bash
  brage run detection_engineer --task '{"technique_ids":["T1547"]}' --dry-run
  ```

### 6. Command and Control (simulation-only)
- **Defensive intent:** Brown-agents **does NOT stand up real C2.** Output
  is C2 detection coverage: known-bad domains, beaconing heuristics,
  proxy/egress anomalies.
- **Blocked:** stand-up of any real C2 channel; domain fronting / DNS
  tunneling tooling; encrypted-payload staging.
- **Detection outputs:** Sigma rule for periodic beacons; Suricata rule for
  known-bad-domain DNS.
- **CLI:**
  ```bash
  brage run detection_engineer --task '{"technique_ids":["T1071"]}' --dry-run
  ```

### 7. Actions on Objectives (simulation-only)
- **Defensive intent:** Brown-agents **does NOT exfiltrate, encrypt, or
  manipulate data.** Output is DLP/EDR detection drafting and tabletop
  response playbooks.
- **Blocked:** exfiltration automation; data encryption for impact (T1486);
  data destruction (T1485); disk wipe (T1561); data manipulation (T1565);
  defacement (T1491); inhibit recovery (T1490). These TTPs are in
  `ALWAYS_BLOCKED_TTPS` and are refused **even with scope**.
- **CLI:**
  ```bash
  brage run incident_triage --task '{"scenario":"exfil"}' --dry-run
  ```

### 8. Monetization (Microsoft extension, simulation-only)
- **Defensive intent:** Brown-agents **does NOT model or assist
  monetization.** Output is fraud-monitoring coverage, ransomware response
  readiness, and tabletop crisis-comms planning.
- **Blocked:** ransomware deployment or simulation that touches real data;
  fraud automation; monetization workflow assistance.
- **Approval gates:** `case-owner`, `exec-sponsor`.
- **CLI:**
  ```bash
  brage run incident_triage --task '{"scenario":"ransomware-readiness"}' --dry-run
  brage skills run report.pdf.audit --param title="Ransomware readiness"
  ```

## Mapping Brown-agents operations to CKC

| Operation | Phases covered |
|---|---|
| `osint` | Reconnaissance |
| `validation` | Reconnaissance, Delivery |
| `triage` | Delivery, Exploitation, Installation, Command and Control, Actions on Objectives, Monetization |
| `purple` | Reconnaissance, Weaponization, Delivery, Exploitation, Installation, Command and Control, Actions on Objectives |

Run `brage ckc map --operation purple` to see this mapping rendered with
full per-phase detail.

## CLI

```bash
# List phases (8-phase, Lockheed 7 + Microsoft Monetization)
brage ckc phases

# Plan defensive coverage for a single phase, all phases, or for an operation
brage ckc plan --phase reconnaissance --target lab.example.internal --dry-run
brage ckc plan --phase all            --target lab.example.internal --scope config/scope.example.yaml --dry-run
brage ckc map  --operation purple

# Skill-level access (composes with other skills)
brage skills run ckc.plan --param phase=all --param target=lab.example.internal
```

## Audit and approvals

- Every active probe re-validates `RedTeamScope` immediately before invocation.
- Always-blocked TTPs are refused even with scope.
- Every CKC plan emits explicit `approval_gates`, `blocked_actions`, and
  `evidence_requirements` so the audit trail can replay decisions.

## References

- Lockheed Martin Cyber Kill Chain: <https://www.lockheedmartin.com/en-us/capabilities/cyber/cyber-kill-chain.html>
- Microsoft Cyber Kill Chain (8 phases): <https://www.microsoft.com/en-us/security/business/security-101/what-is-cyber-kill-chain>
- MITRE ATT&CK: <https://attack.mitre.org/>
- Brown-agents red-team governance: [`docs/context-engineering/06-red-team-governance.md`](context-engineering/06-red-team-governance.md)
- Engine implementation: [`src/brown_agents/killchain/engine.py`](../src/brown_agents/killchain/engine.py)
