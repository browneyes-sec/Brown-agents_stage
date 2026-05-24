"""Built-in skills shipped with Brown-agents.

Every skill below is dry-run by default. None of them perform a real
side-effect from this module. They emit ``SkillPlan`` objects that operators
review and act on with their own credentials and scope.
"""
from __future__ import annotations

from typing import Any

from ..dtp.schema import DTPTaskPacket
from .base import BaseSkill, SkillManifest, SkillPlan, SkillStep

# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------


class PdfAuditReportSkill(BaseSkill):
    """Plan a defensive audit PDF report.

    The skill emits a deterministic build plan (sections, sources, render
    command). Actual rendering happens out-of-band; the framework never
    writes a PDF to disk on its own.
    """

    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="report.pdf.audit",
            version="1.0.0",
            category="reporting",
            summary="Plan an analyst-reviewable defensive audit PDF.",
            description=(
                "Produces a structured report blueprint (sections, sources, "
                "classification, references) the operator renders with their own "
                "PDF toolchain. No rendering or file write occurs here."
            ),
            capabilities=["report.pdf"],
            inputs={
                "title": "Report title.",
                "audience": "soc | ir | exec | audit.",
                "case_id": "Case identifier.",
            },
            outputs={"plan": "Section-by-section build plan."},
            requires_approval=True,
            safety_profile="defensive",
            references=[
                "https://attack.mitre.org/",
                "https://owasp.org/www-project-web-security-testing-guide/",
            ],
            tags=["report", "pdf", "audit"],
        )

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan:
        title = str(params.get("title", "Defensive Audit Report"))
        audience = str(params.get("audience", "audit"))
        case_id = str(params.get("case_id", "unspecified"))
        steps = [
            SkillStep(
                title="Compose front matter",
                action="render section 'title-page'",
                rationale=f"audience={audience}, case={case_id}",
            ),
            SkillStep(
                title="Executive summary",
                action="render section 'summary'",
                rationale="High-signal findings for leadership review.",
            ),
            SkillStep(
                title="Findings and detections",
                action="render section 'findings'",
                rationale="Pull from detection_library and hunt_findings collections.",
            ),
            SkillStep(
                title="Cyber Kill Chain mapping",
                action="render section 'ckc-mapping'",
                rationale="Map observed/expected activity to the 8-phase CKC model.",
            ),
            SkillStep(
                title="Recommendations",
                action="render section 'recommendations'",
                rationale="Defensive controls + detection gaps + retest schedule.",
            ),
            SkillStep(
                title="Hand-off",
                action="emit build command",
                rationale="Operator runs build with their own credentials.",
                requires_approval=True,
            ),
        ]
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"PDF audit plan for '{title}'",
            steps=steps,
            requires_approval=True,
            approval_gates=["audit-lead", "case-owner"],
            safety_notes=[
                "Redact PII before rendering.",
                "TLP must be honored in the output's classification footer.",
            ],
            references=self.manifest().references,
        )


# ---------------------------------------------------------------------------
# Notification
# ---------------------------------------------------------------------------


class EmailNotifySkill(BaseSkill):
    """Plan an outbound notification email.

    This skill NEVER sends mail. It emits an envelope plan that operators
    feed into their own MTA / SMTP service. The recipient list and subject
    must be explicit; broadcast lists are rejected.
    """

    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="notify.email",
            version="1.0.0",
            category="notification",
            summary="Plan a targeted notification email envelope.",
            description=(
                "Builds a JSON envelope (to, cc, subject, body, classification) "
                "for operator review. Refuses to plan mass / wildcard "
                "destinations. Never delivers mail from this process."
            ),
            capabilities=["notify.email"],
            inputs={
                "to": "Comma-separated recipients (no wildcards).",
                "subject": "Subject line.",
                "body": "Plain-text or markdown body.",
            },
            outputs={"envelope": "Deliverable JSON envelope (no transport)."},
            requires_approval=True,
            safety_profile="defensive",
            tags=["notification", "email"],
        )

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan:
        raw_to = str(params.get("to", "")).strip()
        subject = str(params.get("subject", "Brown-agents notification"))
        body = str(params.get("body", "(body not supplied)"))
        recipients = [r.strip() for r in raw_to.split(",") if r.strip()]
        blocked: list[str] = []
        for r in recipients:
            if "*" in r or r.startswith("@") or r.endswith("@") or "@" not in r:
                blocked.append(r)
        approved = [r for r in recipients if r not in blocked]
        steps: list[SkillStep] = []
        if blocked:
            steps.append(
                SkillStep(
                    title="Reject malformed / wildcard recipients",
                    action="drop",
                    rationale=f"unsafe addresses: {blocked}",
                    safety_notes=["Mass / wildcard distribution is blocked by policy."],
                )
            )
        steps.append(
            SkillStep(
                title="Build envelope",
                action="render JSON {to, subject, body}",
                rationale="Operator pipes envelope into local MTA.",
                target=",".join(approved) if approved else None,
                requires_approval=True,
            )
        )
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"Email envelope to {len(approved)} recipient(s)",
            steps=steps,
            requires_approval=True,
            approval_gates=["case-owner"],
            safety_notes=[
                "No transport happens here.",
                "Recipients must be explicit; no wildcards.",
                f"subject={subject!r}",
                f"body_chars={len(body)}",
            ],
            blocked_actions=[
                "send email automatically",
                "send to wildcard / broadcast lists",
                "include credentials or unredacted PII",
            ],
        )


# ---------------------------------------------------------------------------
# Scheduled automation
# ---------------------------------------------------------------------------


class ScheduleCronSkill(BaseSkill):
    """Plan a scheduled recurring agent workflow.

    Emits a crontab-style descriptor for operator review. Does NOT register
    the schedule with any host scheduler. The actual install of the schedule
    is left to the operator's controlled automation platform.
    """

    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="schedule.cron",
            version="1.0.0",
            category="automation",
            summary="Plan a recurring agent workflow (crontab descriptor).",
            description=(
                "Validates a cron expression and an agent/suite target. Emits "
                "a descriptor + manual install instructions. Never modifies "
                "the host's crontab."
            ),
            capabilities=["schedule.cron"],
            inputs={
                "agent": "Agent or suite name.",
                "cron": "Five-field cron expression in operator's local time.",
            },
            outputs={"descriptor": "Plain-text descriptor + install hint."},
            requires_approval=True,
            safety_profile="defensive",
            tags=["scheduler", "automation", "cron"],
        )

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan:
        agent = str(params.get("agent", "")).strip()
        cron = str(params.get("cron", "")).strip()
        steps: list[SkillStep] = []
        blocked: list[str] = []
        if not _looks_like_cron(cron):
            blocked.append(f"invalid cron expression: {cron!r}")
        steps.append(
            SkillStep(
                title="Validate cron expression",
                action="parse five-field cron",
                rationale="Reject unparseable expressions before operator install.",
                safety_notes=["Sub-minute schedules are rejected."],
            )
        )
        steps.append(
            SkillStep(
                title="Render descriptor",
                action=f"emit '{cron} brage run {agent} --dry-run'",
                rationale="Hand-off line operator pipes into their controlled scheduler.",
                target=agent or None,
                requires_approval=True,
            )
        )
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"Recurring workflow plan for {agent or 'agent'}",
            steps=steps,
            requires_approval=True,
            approval_gates=["case-owner", "platform-owner"],
            safety_notes=[
                "Schedule is NEVER registered automatically.",
                "Recurring runs default to --dry-run; live runs require a fresh approval each window.",
            ],
            blocked_actions=blocked,
        )


def _looks_like_cron(expr: str) -> bool:
    parts = expr.split()
    if len(parts) != 5:
        return False
    return all(p.replace("*", "").replace("/", "").replace(",", "").replace("-", "").isdigit() or p == "*" for p in parts)


# ---------------------------------------------------------------------------
# Assessment lifecycle
# ---------------------------------------------------------------------------


class ReassessmentSkill(BaseSkill):
    """Plan a periodic reassessment against a defined system or service.

    Produces a step-by-step reassessment plan: scope re-check, prior-finding
    diff, control-validation queries, detection delta, and report build.
    """

    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="assessment.reassess",
            version="1.0.0",
            category="assessment",
            summary="Plan a periodic reassessment for a tracked system.",
            description=(
                "Walks prior findings, queues a fresh passive enrichment, "
                "rebuilds detection coverage, and emits a delta report plan."
            ),
            capabilities=["assessment.reassess"],
            inputs={
                "system": "Logical name of the system under reassessment.",
                "case_id": "Case identifier to re-open.",
            },
            outputs={"plan": "Reassessment plan with referenced prior findings."},
            requires_approval=True,
            safety_profile="defensive",
            composes_with=["report.pdf.audit", "ckc.plan"],
            tags=["assessment", "reassess"],
        )

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan:
        system = str(params.get("system", "unspecified-system"))
        case_id = str(params.get("case_id", "unspecified"))
        steps = [
            SkillStep(
                title="Re-validate scope",
                action="brage tools plan scope_validate --target config/scope.example.yaml",
                rationale="Ensure the scope still authorizes this system.",
            ),
            SkillStep(
                title="Pull prior findings",
                action=f"brage run memory_retriever --task '{{\"case_id\":\"{case_id}\"}}'",
                rationale="Diff current state against the previous assessment.",
            ),
            SkillStep(
                title="Refresh passive enrichment",
                action="brage run osint --task '{\"target\":\"" + system + "\"}' --dry-run",
                rationale="Cheap, passive baseline before any active validation.",
            ),
            SkillStep(
                title="Validate detection coverage",
                action="brage run triage --dry-run",
                rationale="Detection engineer re-runs against current ruleset.",
            ),
            SkillStep(
                title="Emit delta report",
                action="brage skills run report.pdf.audit",
                rationale="Report the delta vs. prior assessment.",
                requires_approval=True,
            ),
        ]
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"Reassessment plan for {system}",
            steps=steps,
            requires_approval=True,
            approval_gates=["case-owner", "audit-lead"],
            safety_notes=[
                "Passive-first; no active probe unless scope re-validation passes.",
            ],
        )


class ServiceRetakeSkill(BaseSkill):
    """Plan a focused 'retake' against a specific service.

    Useful when a previous assessment flagged controls that needed remediation
    and the operator wants to re-test only those controls.
    """

    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="assessment.retake",
            version="1.0.0",
            category="assessment",
            summary="Plan a focused control-retake for a specific service.",
            description=(
                "Narrower than reassess: targets specific failed/at-risk controls "
                "from a prior report and emits a control-by-control retest plan."
            ),
            capabilities=["assessment.retake"],
            inputs={
                "service": "Service name.",
                "controls": "Comma-separated control identifiers to retest.",
            },
            outputs={"plan": "Per-control retest plan."},
            requires_approval=True,
            safety_profile="defensive",
            composes_with=["report.pdf.audit"],
            tags=["assessment", "retake", "control"],
        )

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan:
        service = str(params.get("service", "unspecified-service"))
        controls_raw = str(params.get("controls", ""))
        controls = [c.strip() for c in controls_raw.split(",") if c.strip()] or ["UNSPECIFIED"]
        steps: list[SkillStep] = []
        for c in controls:
            steps.append(
                SkillStep(
                    title=f"Retest control {c}",
                    action=f"brage run triage --task '{{\"control\":\"{c}\",\"service\":\"{service}\"}}' --dry-run",
                    rationale="Re-verify the specific control flagged in prior report.",
                    target=c,
                )
            )
        steps.append(
            SkillStep(
                title="Emit delta report",
                action="brage skills run report.pdf.audit",
                rationale="Summarize pass/fail per retested control.",
                requires_approval=True,
            )
        )
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"Retake plan for {service} ({len(controls)} control(s))",
            steps=steps,
            requires_approval=True,
            approval_gates=["case-owner"],
            safety_notes=["Limited blast radius: only controls listed are retested."],
        )


# ---------------------------------------------------------------------------
# Purple-team / CKC
# ---------------------------------------------------------------------------


class PurpleExerciseSkill(BaseSkill):
    """Plan a purple-team exercise built around a defensive validation loop.

    The skill chains: adversary-emulation plan (no payloads), detection draft,
    detection validation, and lessons-learned report.
    """

    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="purple.exercise",
            version="1.0.0",
            category="purple",
            summary="Plan a defensive purple-team exercise (no payloads).",
            description=(
                "Couples adversary-emulation TTPs (planned, non-destructive) "
                "with detection coverage validation and lessons-learned write-up."
            ),
            capabilities=["purple.exercise"],
            inputs={
                "technique_ids": "Comma-separated ATT&CK technique IDs.",
                "scope": "Path to RedTeamScope YAML.",
            },
            outputs={"plan": "Purple exercise plan with paired detections."},
            requires_approval=True,
            safety_profile="redteam-scoped",
            composes_with=["ckc.plan", "report.pdf.audit"],
            references=["https://attack.mitre.org/"],
            tags=["purple", "adversary-emulation"],
        )

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan:
        raw = str(params.get("technique_ids", ""))
        techniques = [t.strip() for t in raw.split(",") if t.strip()]
        scope = str(params.get("scope", "config/scope.example.yaml"))
        steps: list[SkillStep] = [
            SkillStep(
                title="Validate engagement scope",
                action=f"brage tools plan scope_validate --target {scope}",
                rationale="Refuse to plan if scope is expired or leaks blocked TTPs.",
            )
        ]
        for tid in techniques or ["T1059.001"]:
            steps.append(
                SkillStep(
                    title=f"Adversary emulation plan for {tid}",
                    action=f"brage ckc plan --phase exploitation --target lab --scope {scope}",
                    rationale="Tabletop / lab-only emulation; never against production.",
                    target=tid,
                    safety_notes=[
                        "No exploit payload, no real C2, no destructive action.",
                    ],
                )
            )
            steps.append(
                SkillStep(
                    title=f"Detection draft for {tid}",
                    action=f"brage run triage --task '{{\"technique\":\"{tid}\"}}' --dry-run",
                    rationale="Pair every emulated TTP with a detection rule draft.",
                )
            )
        steps.append(
            SkillStep(
                title="Lessons-learned report",
                action="brage skills run report.pdf.audit",
                rationale="Capture detection-gap deltas and remediation owners.",
                requires_approval=True,
            )
        )
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"Purple exercise plan ({len(techniques)} TTPs)",
            steps=steps,
            requires_approval=True,
            approval_gates=["red-lead", "blue-lead", "engagement-sponsor"],
            safety_notes=[
                "Adversary emulation only; no payloads/exploits/persistence.",
                "Lab-scoped targets; production probes require fresh approval.",
            ],
            blocked_actions=[
                "weaponized payload generation",
                "credential dumping / harvesting",
                "lateral movement automation",
                "persistence installation",
                "real C2 channel establishment",
                "data exfiltration",
                "destructive impact (T1486/T1485/T1561/T1565/T1491/T1490)",
            ],
            references=self.manifest().references,
        )


class CkcPlanSkill(BaseSkill):
    """Plan defensive coverage across the 8-phase Cyber Kill Chain.

    Delegates to ``killchain.engine.plan_phase``. This skill is the
    primary CLI-facing way for operators to render a CKC plan as a skill
    step list with explicit blocked actions.
    """

    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="ckc.plan",
            version="1.0.0",
            category="killchain",
            summary="Plan defensive coverage across the Cyber Kill Chain.",
            description=(
                "Maps a target/operation to allowed probes, required approvals, "
                "blocked actions, evidence requirements, and detection outputs "
                "for each of the 8 CKC phases (Lockheed 7 + Microsoft Monetization)."
            ),
            capabilities=["ckc.plan"],
            inputs={
                "phase": "Phase id or 'all'.",
                "target": "Target identifier (logical name or in-scope key).",
                "scope": "Path to RedTeamScope YAML for active phases.",
            },
            outputs={"plan": "Phase-by-phase defensive plan."},
            requires_approval=True,
            safety_profile="defensive",
            composes_with=["purple.exercise", "report.pdf.audit"],
            references=[
                "https://www.lockheedmartin.com/en-us/capabilities/cyber/cyber-kill-chain.html",
                "https://www.microsoft.com/en-us/security/business/security-101/what-is-cyber-kill-chain",
            ],
            tags=["killchain", "ckc"],
        )

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan:
        from ..killchain.engine import plan_for as ckc_plan_for

        phase = str(params.get("phase", "all"))
        target = str(params.get("target", "lab-target"))
        scope = str(params.get("scope", "config/scope.example.yaml"))
        rendered = ckc_plan_for(phase=phase, target=target, scope_path=scope)
        steps = [
            SkillStep(
                title=f"Phase {p['phase']} :: {p['title']}",
                action="; ".join(p["cli"]) if p["cli"] else "(no CLI step — analysis only)",
                rationale=p["defensive_intent"],
                target=target,
                safety_notes=p["blocked_actions"],
                requires_approval=p["requires_approval"],
            )
            for p in rendered["phases"]
        ]
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"CKC plan ({rendered['phase_count']} phase(s)) for {target}",
            steps=steps,
            requires_approval=True,
            approval_gates=rendered["approval_gates"],
            safety_notes=rendered["safety_notes"],
            references=self.manifest().references,
            blocked_actions=rendered["blocked_actions"],
        )


# ---------------------------------------------------------------------------
# Memory hygiene
# ---------------------------------------------------------------------------


class MemoryAuditSkill(BaseSkill):
    """Audit memory-collection hygiene (classification, TLP, retention)."""

    @classmethod
    def manifest(cls) -> SkillManifest:
        return SkillManifest(
            name="memory.audit",
            version="1.0.0",
            category="memory",
            summary="Audit ChromaDB collection hygiene for classification/TLP.",
            description=(
                "Plan a read-only sweep over configured memory collections, "
                "flagging records missing required metadata or violating "
                "retention. No deletes performed."
            ),
            capabilities=["memory.audit"],
            inputs={"collection": "Collection name or 'all'."},
            outputs={"plan": "Memory hygiene plan."},
            requires_approval=False,
            safety_profile="defensive",
            tags=["memory", "audit", "hygiene"],
        )

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan:
        collection = str(params.get("collection", "all"))
        steps = [
            SkillStep(
                title="Enumerate target collections",
                action=(
                    "brage tools plan memory_query --target all"
                    if collection == "all"
                    else f"brage tools plan memory_query --target {collection}"
                ),
                rationale="Read-only enumeration.",
                requires_approval=False,
            ),
            SkillStep(
                title="Flag missing classification/TLP",
                action="filter records where classification is null or tlp is null",
                rationale="Hygiene gate per docs/context-engineering/04-memory-chromadb.md.",
                requires_approval=False,
            ),
            SkillStep(
                title="Flag retention overruns",
                action="filter records where created_at + retention_days < now",
                rationale="Surface candidates for sweep; never delete here.",
                requires_approval=True,
            ),
        ]
        return SkillPlan(
            skill=self.name,
            version=self.version,
            summary=f"Memory hygiene plan ({collection})",
            steps=steps,
            requires_approval=False,
            safety_notes=["Read-only. Deletes happen via ChromaMemoryClient.sweep()."],
        )
