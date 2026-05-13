# DTP — Defensive Tasking Protocol

The **DTP** is the canonical task envelope that flows between the CLI, the
orchestrator, agents, tools, and MCP clients in Brown-agents_stage. It
captures both the *task* and the *safety context* in a single auditable
record.

## Why DTP

A task is more than a payload. To run safely it must also carry:

- *who* requested it (`requested_by`, `actor`),
- *what* it touches (target keys, ATT&CK techniques),
- *how* it is allowed to execute (`execution_mode`),
- *what authorization* backs it (scope, approvals),
- *what evidence/classification* applies (TLP, classification, redactions),
- *which case* it belongs to (`evidence.case_id`).

DTP unifies these so every component agrees on the rules.

## Packet shape

```python
@dataclass
class DTPTaskPacket:
    task_id: str
    kind: DTPTaskKind
    title: str
    description: str
    requested_by: str
    payload: dict[str, Any]
    classification: Classification = "internal"
    tlp: TLP = "amber"
    evidence: DTPEvidence
    safety: DTPSafety
    created_at: datetime
    parent_task_id: str | None
    trace_id: str | None
    schema_version: int = 1
```

`DTPSafety` is the safety substructure:

```python
@dataclass
class DTPSafety:
    safety_profile: Literal["defensive", "redteam-scoped"]
    execution_mode: Literal["dry_run", "human_review", "authorized"]
    scope_engagement_id: str | None
    approvals: list[DTPApproval]
    target_keys: list[str]
    technique_ids: list[str]
    refused: bool
    refusal_reason: str | None
    defensive_alternative: str | None
```

## Task kinds

| Kind | Description | Default mode |
|---|---|---|
| `hunt` | Hypothesis-driven hunt over telemetry | `human_review` |
| `detect` | Detection-rule authoring (Sigma/KQL/SPL/YARA) | `human_review` |
| `triage` | Incident triage from alerts | `human_review` |
| `report` | Audience-specific report generation | `human_review` |
| `memory` | Audited query/write into ChromaDB | `human_review` |
| `osint.enrich` | Passive OSINT enrichment | `human_review` |
| `validation.plan` | Authorized validation planning | `dry_run` (forced) |
| `suite.assess` | Recommend an agent suite | `human_review` |
| `tool.invoke` | Composable tool envelope | `dry_run` (forced) |

`ALWAYS_DRY_RUN_KINDS = {"validation.plan", "tool.invoke"}`. To switch them
to `authorized`, the packet **must** carry a `scope_engagement_id` and at
least one `DTPApproval`. `validate_packet(...)` enforces this.

## Execution modes

- `dry_run` — plan-only. Tools return `ToolPlan`s; agents may still emit
  read-only outputs (drafts, hypotheses).
- `human_review` — produced for analyst review; no live action yet.
- `authorized` — live action permitted by an approver. Requires a valid
  `RedTeamScope` token for redteam-scoped work.

## Evidence

`DTPEvidence` lists memory collections, artifact URIs, and redactions. It
is the surface the audit log keys on for case linkage.

## Audit projection

`packet_to_audit_detail(packet)` returns the audit-safe subset of a packet
(task_id, kind, classification, tlp, safety_profile, execution_mode, scope
reference, technique ids, target keys, refusal, case id). The full packet
is never persisted unredacted.

## Validation rules (excerpt)

- `task_id` non-empty
- `kind` in the allowed set
- `classification` in `{public, internal, restricted}`
- `tlp` in `{white, green, amber, red}`
- `tlp=red` implies `classification=restricted`
- For `ALWAYS_DRY_RUN_KINDS` in `authorized` mode: scope + approval required
- `redteam-scoped` packets in non-dry-run modes must reference a scope

See `src/brown_agents/dtp/schema.py::validate_packet` for the authoritative
implementation.

## Wire format

DTP packets serialize via `DTPTaskPacket.to_dict()` to a stable JSON shape.
The schema version is the first field; consumers MUST refuse unknown
versions rather than silently degrade.

## Compatibility with `ContextPacket`

The legacy `ContextPacket` (in `brown_agents.agents.base`) remains the
in-process view passed to a single agent's `run()` method. DTP is the
**outer** envelope that wraps multi-agent flows; the orchestrator unpacks a
DTP packet into one or more `ContextPacket`s.
