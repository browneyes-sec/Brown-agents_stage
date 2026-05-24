# Skills — long-form authoring guide

> The skills layer is the Brown-agents equivalent of a Vercel integration:
> declarative metadata + a tiny handler. See the top-level
> [`/skills.md`](../skills.md) for the inventory of built-in skills and the
> CLI surface. This guide is the long-form authoring reference.

## Architecture

```
src/brown_agents/skills/
  __init__.py        # public exports
  base.py            # BaseSkill, SkillManifest, SkillPlan, SkillStep, SkillResult
  registry.py        # SkillRegistry, default_skill_registry, compose()
  builtins.py        # shipped skills (report.pdf.audit, ckc.plan, ...)
```

A skill is a small class with three responsibilities:

1. Declare a `SkillManifest` (name, version, inputs/outputs, capabilities,
   safety profile, references).
2. Implement `plan(params, packet)` returning a `SkillPlan` (list of
   `SkillStep`s, approval gates, safety notes, blocked actions).
3. Optionally override `invoke(params, packet, approve=False)` if the skill
   absolutely must perform a side-effect. The default `invoke` returns the
   dry-run plan without any I/O.

## Safety contract

- A skill **never** performs the side-effect implied by its name. It plans
  it. The operator runs the plan with their own credentials.
- A skill that wraps a `redteam-scoped` agent inherits that scope
  requirement; missing scope produces a refusal, not a downgrade.
- Composed plans (via `SkillRegistry.compose`) inherit the strictest
  safety profile and approval gates of their components.
- No skill may load or render real secrets, credentials, or unredacted PII.
- Skills do not bypass any safety gate — they wrap tools/agents/management
  primitives; they do not replace them.

## Lifecycle

| Verb | CLI | Behavior |
|---|---|---|
| list | `brage skills list` | Enumerate manifests in the registry. |
| discover | `brage skills list --capability ...` | Filter by capability tag. |
| validate | `brage skills validate <name>` | Check inputs against manifest schema. |
| run | `brage skills run <name>` | Render a dry-run `SkillPlan`. |
| compose | `brage skills compose a b c` | Stitch multiple `SkillPlan`s with shared gates. |
| install | (stub) | Reserved for future package-style install flow. |

## Authoring a new skill

```python
# src/brown_agents/skills/builtins.py (or a new module)
from .base import BaseSkill, SkillManifest, SkillPlan, SkillStep


class MySkill(BaseSkill):
    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="my.skill",
            version="0.1.0",
            category="reporting",
            summary="One-line summary.",
            description="Longer description for the inventory.",
            capabilities=["report.pdf"],
            inputs={"title": "Report title."},
            outputs={"plan": "Section build plan."},
            requires_approval=True,
            safety_profile="defensive",
            references=["https://example.invalid"],
            tags=["report"],
        )

    def plan(self, params, packet=None):
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"Render plan for {params.get('title', '?')}",
            steps=[
                SkillStep(
                    title="Compose front matter",
                    action="render section 'title-page'",
                    rationale="standard report header",
                ),
            ],
            requires_approval=True,
            approval_gates=["case-owner"],
            safety_notes=["Redact PII before rendering."],
        )
```

Register it in `SkillRegistry`:

```python
# src/brown_agents/skills/registry.py
from .builtins import MySkill
...
reg.register(MySkill())
```

Add tests under `tests/test_skills.py` covering: manifest exposure, validate
errors, plan structure, and any blocked-action enforcement.

## Composing skills

```python
from brown_agents.skills import default_skill_registry

reg = default_skill_registry()
plan = reg.compose(
    ["ckc.plan", "report.pdf.audit"],
    params={
        "ckc.plan": {"phase": "reconnaissance", "target": "lab.example.internal"},
        "report.pdf.audit": {"title": "CKC recon coverage", "audience": "audit"},
    },
)
print(plan.to_dict())
```

CLI equivalent:

```bash
brage skills compose ckc.plan report.pdf.audit \
  --param ckc.plan:phase=reconnaissance \
  --param ckc.plan:target=lab.example.internal \
  --param report.pdf.audit:title="CKC recon coverage"
```

## Related

- [`/skills.md`](../skills.md) — top-level inventory and CLI surface.
- [`/agents.md`](../agents.md) — agent inventory.
- [`docs/cyberKillchain.md`](cyberKillchain.md) — CKC reference.
- [`docs/adr/0005-skills-and-killchain.md`](adr/0005-skills-and-killchain.md)
  — decision record for skills + CKC.
