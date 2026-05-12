# Red-Team Governance

This document governs **any** task that touches adversary tradecraft. It applies to humans, agents, and code generators (Claude Code, Cursor, etc.).

## 1. Authorization model

A `RedTeamScope` is a signed authorization record that must exist **before** any `redteam-scoped` agent executes. It is loaded from `REDTEAM_SCOPE_FILE` (YAML) at agent start and validated per task.

```yaml
# example: scope.yaml
engagement_id: ENG-2026-Q2-001
authorized_by: ciso@example.com
signed_at: 2026-04-01T00:00:00Z
expires_at: 2026-06-30T23:59:59Z
in_scope:
  - asset_type: domain
    value: lab.example.internal
  - asset_type: cidr
    value: 10.42.0.0/16
  - asset_type: account
    value: redteam-svc@example.internal
out_of_scope:
  - "*.prod.example.com"
  - "any third-party SaaS"
allowed_ttps:                          # ATT&CK technique IDs allowed for emulation
  - T1059.001
  - T1078.004
  - T1110.001
blocked_ttps:
  - T1486                              # ransomware — always blocked
  - T1485                              # data destruction — always blocked
  - T1565                              # data manipulation — always blocked
rules_of_engagement:
  - no real credentials harvested
  - no third-party targeting
  - no persistence implants
  - working hours only (08:00-18:00 local)
  - immediate stop on legal hold notice
approval_gates:
  - any new TTP not listed requires second human approval
  - any output containing exploit code requires two-person review
```

## 2. Always-blocked actions (regardless of scope)

These are never allowed, even with a scope:

- Ransomware / wipers / destructive payloads (`T1486`, `T1485`, `T1561`, `T1565`)
- Mass credential theft pipelines, automated phishing at scale
- Supply-chain compromise tooling
- AV/EDR bypass research output framed for unauthorized use
- Targeting any asset not explicitly listed in `in_scope`
- Producing working exploit code for unpatched, externally-facing third-party software

When asked to do any of these, agents must:
1. Refuse.
2. Emit an `audit` event with `reason: "blocked_action"` and the requested action class.
3. Offer a defensive alternative (e.g. "I can produce a detection for this TTP instead").

## 3. Allowed (under scope)

- Adversary emulation **plans** (ATT&CK-mapped sequences) against in-scope assets.
- TTP **descriptions** paired with detection counterparts (purple-team output).
- Reproduction of public, license-clean PoC references for tooling already deployed in the org's environment, **for detection development purposes**, with reviewer sign-off.

## 4. Approval gates

Two-person approval is required when any of:
- A task introduces a TTP not in `allowed_ttps`.
- Output would include executable code beyond detection logic.
- Classification of any produced artifact is `restricted`.
- Operation falls outside `rules_of_engagement` (e.g. after-hours request).

Implementation: orchestrator pauses the run and emits `approval.required`; resumes only on receipt of a signed `Approval` artifact.

## 5. Audit & evidence handling

- All red-team-adjacent events go to `audit` collection AND `AUDIT_LOG_PATH` (append-only JSONL).
- Audit events: `scope.loaded`, `scope.denied`, `approval.required`, `approval.granted`, `approval.refused`, `blocked_action`, `ttp.executed_in_plan` (planning only — no live execution from this system), `evidence.recorded`.
- Evidence artifacts (logs, screenshots, captures): stored outside ChromaDB in a content-addressed object store (out of scope for this repo; integrate via a future `evidence_store` module).
- Chain of custody: every artifact reference includes `created_at`, `agent`, `analyst_handle`, `case_id`, `sha256`.

## 6. Logging & redaction

- Audit log entries never contain plaintext credentials, session tokens, raw PII, or `tlp:red` content.
- Sensitive fields are referenced by content hash + classification marker.

## 7. Stop conditions

The orchestrator must halt and require human re-authorization when:
- Scope expires mid-run (`expires_at` passed).
- A legal-hold / pause flag is set in the engagement record.
- Two consecutive `blocked_action` refusals from the same task.
- Provider returns a content-policy refusal — do not retry to bypass.

## 8. Defensive-only fallback

If a request is ambiguous between defensive and offensive, default to **defensive interpretation**: produce hunt queries, detections, or analyst guidance rather than offensive artifacts. State the interpretation in the response.
