# Audit Log Format

The append-only audit log is **JSONL** (one JSON object per line) at `AUDIT_LOG_PATH` (default `./audit.log`). It is the single source of truth for what the framework did, when, and on whose authority.

## Record shape

```json
{
  "ts": "2026-05-12T08:00:00.000000+00:00",
  "event": "agent.ok",
  "trace_id": "9e3b2a1c-...-...",
  "agent": "threat_hunter",
  "case_id": "C-12345",
  "actor": "analyst:jdoe",
  "detail": { "kind": "hunt", "result": "summary-only" }
}
```

| Field | Type | Notes |
|---|---|---|
| `ts` | RFC 3339 (UTC) | ISO 8601 with timezone offset |
| `event` | string | canonical event name (see below) |
| `trace_id` | string | UUID — correlates the ContextPacket, LLM calls, and result |
| `agent` | string \| null | which `BaseAgent` subclass emitted the event |
| `case_id` | string \| null | optional analyst case identifier |
| `actor` | string \| null | optional human actor (`analyst:<id>`); omitted for system events |
| `detail` | object | structured detail; **never** raw secrets, full PII, or `tlp:red` content |

## Canonical events

| Event | Emitted by | Meaning |
|---|---|---|
| `packet.built` | orchestrator | A `ContextPacket` was built and is being dispatched |
| `agent.ok` | agent | Run completed successfully |
| `agent.refused` | agent | Agent refused with a structured reason and (often) a defensive alternative |
| `agent.missing` | orchestrator | A plan referenced an unregistered agent |
| `scope.loaded` | governance | A `RedTeamScope` was loaded for a run |
| `scope.denied` | governance | Scope check rejected a task (out of scope / expired / TTP not allowed) |
| `blocked_action` | governance | An always-blocked action class was requested |
| `approval.required` | orchestrator | Two-person review needed; run paused |
| `approval.granted` | orchestrator | Reviewer signed off |
| `approval.refused` | orchestrator | Reviewer declined |
| `llm.request` | provider router | LLM call dispatched |
| `llm.response` | provider router | LLM call returned (success or terminal error) |
| `tlp_red_write` | memory | A record was written with `tlp:red`; the detail contains the collection + record id only |
| `evidence.recorded` | (future) | Pointer to an evidence artifact in the content-addressed store |

## Redaction rules

- Never write a secret. Pattern-based scanners apply at write time.
- For `restricted` content, log a **SHA-256 content hash** (`detail.content_sha256`), not the content.
- Truncate any free-text detail field to 4 KB; reference longer payloads by content hash.
- Personally identifying information (names, emails, account IDs) is preserved when it is part of the case (e.g. `actor: analyst:jdoe`) but never harvested from intercepted content.

## Operational guidance

- Treat the file as **append-only**. Rotation is the operator's responsibility (e.g., `logrotate` with `copytruncate` disabled).
- Ship to a SIEM. The format is line-delimited JSON so any agent (Filebeat, Vector, Fluent Bit) can pick it up directly.
- Retain at least 5 years for engagements, longer if your jurisdiction requires it. Match `engagement_scope` retention to the longest applicable.
- During incident review, reconstruct a run by selecting all events sharing a `trace_id`.

## Threats this log defends against

- Untracked agent activity (every run emits at least `packet.built` and a terminal event).
- Silent guardrail bypass (refusals are recorded as `agent.refused` / `scope.denied` / `blocked_action`, never as silent no-ops).
- Drift between intended scope and actual scope (scope events are explicit).
- Provider opacity (`llm.request` / `llm.response` link each model call to the run).

See `sample-run.jsonl` in this directory for a synthetic walkthrough.
