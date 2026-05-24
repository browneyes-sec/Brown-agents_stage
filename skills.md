# Brown-agents — Skills

> Vercel-style modular integrations for Brown-agents. A *skill* is a
> discoverable, composable, versioned capability bundle defined by a
> declarative manifest and a small handler class. Skills produce
> `SkillPlan` objects that operators review and act on. Nothing in this
> layer performs a side-effect on its own.

## Why skills

The framework's *tools* layer wraps the smallest unit of action (an OSINT
lookup, a probe plan, a memory query). The *skills* layer sits one level up:
it bundles a small, opinionated workflow with explicit inputs, outputs,
capability tags, approval gates, and composition hints — much like a Vercel
integration / template.

```
agents     -> reasoning units (Sigma drafting, triage, purple coord, ...)
suites     -> opinionated agent + tool chains per operation
skills     -> Vercel-style modular workflows (report, notify, schedule, ...)
tools      -> LangChain-style atomic actions (theharvester, nmap_planner, ...)
```

## Lifecycle verbs

| Verb | CLI | Behavior |
|---|---|---|
| list | `brage skills list` | Enumerate installed skills. |
| discover | `brage skills list --capability ...` | Filter by capability tag. |
| validate | `brage skills validate <name> --param ...` | Check inputs against manifest schema. |
| run | `brage skills run <name> --param ... [--approve]` | Render a dry-run `SkillPlan`. |
| compose | `brage skills compose <a> <b> ... --param a:k=v` | Chain multiple skills into one plan. |
| install | (stub) | Placeholder for the future package-install flow. |

## Built-in skills

| Skill | Category | Capability | Safety profile | Summary |
|---|---|---|---|---|
| `report.pdf.audit` | reporting | `report.pdf` | defensive | Plan an analyst-reviewable audit PDF. Never writes the PDF. |
| `notify.email` | notification | `notify.email` | defensive | Envelope-only email plan. Refuses wildcards / broadcast lists. Never delivers. |
| `schedule.cron` | automation | `schedule.cron` | defensive | Cron descriptor for the operator's controlled scheduler. Never registers. |
| `assessment.reassess` | assessment | `assessment.reassess` | defensive | Periodic reassessment plan (scope re-check + delta). |
| `assessment.retake` | assessment | `assessment.retake` | defensive | Focused control retest plan. |
| `purple.exercise` | purple | `purple.exercise` | redteam-scoped | Purple exercise plan with paired detections. No payloads. |
| `ckc.plan` | killchain | `ckc.plan` | defensive | Phase-by-phase Cyber Kill Chain plan. See [`docs/cyberKillchain.md`](docs/cyberKillchain.md). |
| `memory.audit` | memory | `memory.audit` | defensive | Read-only hygiene sweep for memory collections. |

## Safety contract

- A skill **never** performs the side-effect implied by its name. It plans
  it. The operator runs the plan with their own credentials.
- A skill that wraps a `redteam-scoped` agent inherits that scope
  requirement; missing scope produces a refusal, not a downgrade.
- Composed plans inherit the strictest safety profile and approval gates of
  their components.
- No skill may load or render real secrets, credentials, or unredacted PII.

## CLI examples

```bash
brage skills list
brage skills list --category killchain
brage skills list --capability notify.email

brage skills validate notify.email --param to=soc@example.internal --param subject=alert
brage skills run notify.email --param to=soc@example.internal --param subject=alert --param body="please review"

brage skills run report.pdf.audit --param title="Q2 audit" --param audience=audit --param case_id=C-001
brage skills run schedule.cron --param agent=triage --param "cron=0 6 * * *"
brage skills run ckc.plan --param phase=reconnaissance --param target=lab.example.internal

brage skills compose ckc.plan report.pdf.audit \
  --param ckc.plan:phase=reconnaissance --param ckc.plan:target=lab.example.internal \
  --param report.pdf.audit:title="CKC recon coverage"
```

## Authoring a skill

1. Subclass `BaseSkill` in
   [`src/brown_agents/skills/builtins.py`](src/brown_agents/skills/builtins.py)
   (or a sibling module).
2. Implement `manifest()` returning a `SkillManifest` with capability tags,
   inputs, outputs, references, and safety profile.
3. Implement `plan(params, packet)` returning a `SkillPlan` of `SkillStep`s.
4. Override `invoke(...)` only if a side-effect is unavoidable. The default
   `invoke` returns the dry-run plan with no I/O.
5. Register in
   [`src/brown_agents/skills/registry.py`](src/brown_agents/skills/registry.py).

See [`docs/skills.md`](docs/skills.md) for the long-form authoring guide and
the ADR at [`docs/adr/0005-skills-and-killchain.md`](docs/adr/0005-skills-and-killchain.md).
