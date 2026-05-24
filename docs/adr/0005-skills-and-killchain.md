# ADR-0005: Skills layer and Cyber Kill Chain integration

- **Status**: accepted
- **Date**: 2026-05-13
- **Deciders**: integrations architect (agentic AI), governance liaison

## Context

Brown-agents already has three composability levels: agents, suites, and
tools. As the framework absorbed more workflows (audit reporting,
notifications, scheduled reassessments, purple-team exercises, and Cyber
Kill Chain mapping) the suite layer alone could not express the
*operator-facing* shape of these workflows — inputs, capability tags,
approval gates, composition hints, and human-readable plans.

We also needed a structured, defensively framed adoption of the Cyber Kill
Chain so that operators can plan coverage per phase without the framework
ever crossing the offensive boundary documented in
[`docs/context-engineering/06-red-team-governance.md`](../context-engineering/06-red-team-governance.md).

## Decision

We introduce two new first-class subsystems:

### 1. Skills layer (Vercel-style integrations)

A *skill* is a discoverable, composable, versioned capability bundle. It is
implemented under `src/brown_agents/skills/`:

- `base.py` — `BaseSkill`, `SkillManifest`, `SkillPlan`, `SkillStep`,
  `SkillResult`.
- `registry.py` — `SkillRegistry`, `compose()`, `default_skill_registry()`.
- `builtins.py` — shipped skills.

Built-in skills:

| Skill | Capability |
|---|---|
| `report.pdf.audit` | `report.pdf` |
| `notify.email` | `notify.email` |
| `schedule.cron` | `schedule.cron` |
| `assessment.reassess` | `assessment.reassess` |
| `assessment.retake` | `assessment.retake` |
| `purple.exercise` | `purple.exercise` |
| `ckc.plan` | `ckc.plan` |
| `memory.audit` | `memory.audit` |

CLI verbs: `list / validate / run / compose`. No skill performs the
side-effect implied by its name — every skill emits a `SkillPlan` that the
operator runs with their own credentials, after explicit approval.

### 2. Cyber Kill Chain engine

A new package `src/brown_agents/killchain/` exposes the 8-phase model used
across Brown-agents. The model combines:

- **Lockheed Martin** — original 7 phases (Reconnaissance through Actions on
  Objectives). Source:
  <https://www.lockheedmartin.com/en-us/capabilities/cyber/cyber-kill-chain.html>
- **Microsoft** — adds an 8th *Monetization* phase. Source:
  <https://www.microsoft.com/en-us/security/business/security-101/what-is-cyber-kill-chain>

Each phase carries: allowed probes, blocked actions, detection outputs,
evidence requirements, approval gates, CLI hints, safety class, and source
attribution. CLI commands: `brage ckc phases | plan | map`.

### 3. Purple / black-team safe agents

Added under `src/brown_agents/agents/`:

- `purple_operator` — coordinates authorized purple-team exercises.
- `adversary_emulator` — tabletop-only simulation; refuses payloads,
  exploits, credential dumping, persistence, lateral movement, real C2,
  evasion, and `ALWAYS_BLOCKED_TTPS`.
- `kill_chain_analyst` — defensive CKC mapping.
- `audit_writer`, `notification_coordinator`, `workflow_scheduler`,
  `reassessment_planner`, `retake_planner` — operational scaffolding for
  the audit/reporting / scheduling / reassessment flows. None of them
  perform the side-effect implied by their name.

The colloquial "black-team" label is intentionally absent from the public
agent registry; the role is filled by `adversary_emulator` framed strictly
as simulation-only.

## Consequences

- The framework now publishes a marketplace-style inventory through
  `brage skills list` that operators can read without diving into Python.
- Operators get a uniform plan envelope (`SkillPlan`) for new flows: audit
  PDFs, notifications, schedules, reassessments, retakes, purple exercises,
  CKC plans, and memory hygiene.
- The CKC model is codified once and reused by both the
  `kill_chain_analyst` agent and the `ckc.plan` skill, keeping the
  defensive framing aligned across surfaces.
- We did **not** weaken any safety gate. `ALWAYS_BLOCKED_TTPS` still
  refuses destructive TTPs even with scope. `redteam-scoped` agents still
  refuse without `REDTEAM_SCOPE_FILE`. Skills never bypass tool gates.

## Alternatives considered

- **Skills as `suites`-only**: rejected. Suites describe agent + tool
  chains, but they don't model inputs/outputs, capability tags, or
  composition. A separate first-class layer matched the Vercel-integration
  shape the operator-facing surface wanted.
- **Use one large "purple_team" agent rather than splitting purple +
  emulator + CKC analyst**: rejected. Splitting keeps refusal surfaces
  small, makes blocked capabilities easy to audit, and lets the
  `kill_chain_analyst` work in pure-defensive contexts without involving
  scope at all.
- **Auto-send / auto-schedule / auto-render**: rejected. Operators run
  side-effects with their own credentials and approval gates. The framework
  plans; humans act.

## References

- [`/skills.md`](../../skills.md)
- [`/agents.md`](../../agents.md)
- [`docs/cyberKillchain.md`](../cyberKillchain.md)
- [`docs/skills.md`](../skills.md)
- ADR-0004 (defensive posture): [`docs/adr/0004-defensive-governance-guardrails.md`](0004-defensive-governance-guardrails.md)
