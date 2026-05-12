# Audits

This directory holds **defensive** audit material for the Brown-agents_stage MAF:

- [`security-checklist.md`](security-checklist.md) — checklist used during code review and quarterly self-audits.
- [`audit-log-format.md`](audit-log-format.md) — schema + examples for the structured audit log emitted by every agent run.
- [`sample-run.jsonl`](sample-run.jsonl) — synthetic example of a single run's audit events.

## Scope

These documents cover internal, authorized, **defensive** usage of the framework. They are not a template for offensive operations and must not be reframed as such.

## Cadence

- **Per-PR**: the reviewer goes through `security-checklist.md` for any change that:
  - touches `governance/`, `memory/`, `llm/`, or any agent's `run()` method,
  - adds/relaxes a guardrail,
  - changes a manifest's `safety_profile`,
  - introduces a new external dependency.
- **Quarterly**: the full checklist is walked against `main` and any drift is logged as ADRs or follow-up issues.
- **On incident**: re-run the full checklist plus a focused trace through the relevant `audit.log` window.
