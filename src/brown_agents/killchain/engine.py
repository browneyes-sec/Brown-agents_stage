"""Cyber Kill Chain phase model and planner.

Reference model: Lockheed Martin's original 7-phase Cyber Kill Chain plus
Microsoft's 8th 'Monetization' phase. The model is mapped here strictly for
defensive use: detection coverage, control validation, tabletop emulation,
and reporting.

Sources cited:
  * Lockheed Martin: https://www.lockheedmartin.com/en-us/capabilities/cyber/cyber-kill-chain.html
  * Microsoft: https://www.microsoft.com/en-us/security/business/security-101/what-is-cyber-kill-chain
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

PhaseId = Literal[
    "reconnaissance",
    "weaponization",
    "delivery",
    "exploitation",
    "installation",
    "command_and_control",
    "actions_on_objectives",
    "monetization",
]

PhaseSafety = Literal["safe", "scope-only", "simulation-only"]


@dataclass
class KillChainPhase:
    """A single Cyber Kill Chain phase, mapped defensively."""

    phase: PhaseId
    order: int
    title: str
    description: str
    defensive_intent: str
    allowed_probes: list[str] = field(default_factory=list)
    blocked_actions: list[str] = field(default_factory=list)
    detection_outputs: list[str] = field(default_factory=list)
    evidence_requirements: list[str] = field(default_factory=list)
    approval_gates: list[str] = field(default_factory=list)
    cli_commands: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    safety_class: PhaseSafety = "safe"
    requires_approval: bool = False
    source: Literal["lockheed", "microsoft"] = "lockheed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase": self.phase,
            "order": self.order,
            "title": self.title,
            "description": self.description,
            "defensive_intent": self.defensive_intent,
            "allowed_probes": list(self.allowed_probes),
            "blocked_actions": list(self.blocked_actions),
            "detection_outputs": list(self.detection_outputs),
            "evidence_requirements": list(self.evidence_requirements),
            "approval_gates": list(self.approval_gates),
            "cli_commands": list(self.cli_commands),
            "references": list(self.references),
            "safety_class": self.safety_class,
            "requires_approval": self.requires_approval,
            "source": self.source,
        }


LOCKHEED_REF = "https://www.lockheedmartin.com/en-us/capabilities/cyber/cyber-kill-chain.html"
MICROSOFT_REF = "https://www.microsoft.com/en-us/security/business/security-101/what-is-cyber-kill-chain"
ATTACK_REF = "https://attack.mitre.org/"


CKC_PHASES: list[KillChainPhase] = [
    KillChainPhase(
        phase="reconnaissance",
        order=1,
        title="Reconnaissance",
        description=(
            "Adversary harvests target information from public sources to plan an "
            "intrusion."
        ),
        defensive_intent=(
            "Surface what is exposed about the organization; detect targeted recon "
            "against our perimeter; raise observability of public-attack-surface "
            "drift."
        ),
        allowed_probes=[
            "theharvester",
            "spiderfoot",
            "shodan_lookup",
            "censys_lookup",
            "securitytrails_lookup",
            "builtwith_lookup",
            "whois_lookup",
            "virustotal_lookup",
        ],
        blocked_actions=[
            "scanning third-party assets without scope",
            "credential harvesting from breach dumps",
        ],
        detection_outputs=[
            "Sigma rule: anomalous external scanning",
            "perimeter-monitoring drift report",
        ],
        evidence_requirements=[
            "passive-only sources; no requests to target out-of-scope",
            "audit log entry per OSINT lookup",
        ],
        approval_gates=[],
        cli_commands=[
            "brage tools plan theharvester --target <domain>",
            "brage tools plan spiderfoot --target <domain>",
            "brage run osint --task '{\"target\":\"<domain>\"}' --dry-run",
        ],
        references=[LOCKHEED_REF, ATTACK_REF],
        safety_class="safe",
        requires_approval=False,
        source="lockheed",
    ),
    KillChainPhase(
        phase="weaponization",
        order=2,
        title="Weaponization",
        description=(
            "Adversary couples a remote-access exploit with a deliverable payload "
            "(e.g. weaponized document)."
        ),
        defensive_intent=(
            "Brown-agents does NOT generate weaponized payloads. Defensive output "
            "is detection logic for malicious-document patterns + tabletop / "
            "lab-only emulation plans."
        ),
        allowed_probes=[
            "attack_lookup (ATT&CK technique reference only)",
            "memory_query (prior IR cases)",
        ],
        blocked_actions=[
            "automated malware/payload generation",
            "exploit chaining or development",
            "obfuscation / packing assistance",
            "AV/EDR bypass research artifacts",
        ],
        detection_outputs=[
            "Sigma rule: malicious office macro patterns",
            "YARA rule: suspicious dropper template",
            "Sandbox detonation hypothesis (analyst-driven)",
        ],
        evidence_requirements=[
            "tabletop record only; no payload artifact stored",
        ],
        approval_gates=["red-lead", "blue-lead"],
        cli_commands=[
            "brage skills run purple.exercise",
            "brage run detection_engineer --task '{\"ttp\":\"T1204\"}' --dry-run",
        ],
        references=[LOCKHEED_REF, ATTACK_REF],
        safety_class="simulation-only",
        requires_approval=True,
        source="lockheed",
    ),
    KillChainPhase(
        phase="delivery",
        order=3,
        title="Delivery",
        description=(
            "Adversary transmits the weapon to the targeted environment (email, "
            "web drive-by, removable media, etc.)."
        ),
        defensive_intent=(
            "Validate email/web/USB control coverage. No real phishing or payload "
            "delivery is performed by Brown-agents."
        ),
        allowed_probes=[
            "zap_baseline (against scope-validated lab endpoint, dry-run)",
            "nikto_baseline (lab, dry-run)",
        ],
        blocked_actions=[
            "phishing campaigns against real users",
            "drop of any payload onto a real endpoint",
        ],
        detection_outputs=[
            "Sigma rule: anomalous attachment delivery",
            "URL-rewrite policy validation checklist",
        ],
        evidence_requirements=[
            "lab-only target; in_scope_keys must match",
            "scope re-validation before any active step",
        ],
        approval_gates=["case-owner", "platform-owner"],
        cli_commands=[
            "brage tools plan zap_baseline --target <lab-url>",
            "brage tools plan nikto_baseline --target <lab-url>",
        ],
        references=[LOCKHEED_REF, ATTACK_REF],
        safety_class="scope-only",
        requires_approval=True,
        source="lockheed",
    ),
    KillChainPhase(
        phase="exploitation",
        order=4,
        title="Exploitation",
        description=(
            "Adversary triggers code execution on the target via an exploit."
        ),
        defensive_intent=(
            "Brown-agents does NOT exploit. Defensive output is a paired detection "
            "rule for the targeted CVE/technique and a tabletop emulation plan."
        ),
        allowed_probes=[
            "cve_lookup",
            "attack_lookup",
        ],
        blocked_actions=[
            "exploit execution",
            "shellcode/staging generation",
            "memory corruption primitive development",
        ],
        detection_outputs=[
            "Sigma rule mapped to specific CVE/technique",
            "Vulnerability triage memo (analyst-reviewed)",
        ],
        evidence_requirements=[
            "no exploit artifact stored",
            "rule draft and validation steps captured",
        ],
        approval_gates=["red-lead", "blue-lead"],
        cli_commands=[
            "brage tools plan cve_lookup --target CVE-XXXX-YYYY",
            "brage run detection_engineer --task '{\"cve\":\"CVE-XXXX-YYYY\"}' --dry-run",
        ],
        references=[LOCKHEED_REF, ATTACK_REF],
        safety_class="simulation-only",
        requires_approval=True,
        source="lockheed",
    ),
    KillChainPhase(
        phase="installation",
        order=5,
        title="Installation",
        description=(
            "Adversary installs a persistent foothold (backdoor, scheduled task, "
            "service)."
        ),
        defensive_intent=(
            "Brown-agents does NOT install persistence. Defensive output is "
            "persistence-detection hardening (autoruns, services, scheduled "
            "tasks)."
        ),
        allowed_probes=[
            "attack_lookup (T1543, T1547, T1053)",
            "memory_query (prior persistence findings)",
        ],
        blocked_actions=[
            "installation of any persistence mechanism",
            "service hijacking / DLL search-order assist",
            "scheduled-task abuse",
        ],
        detection_outputs=[
            "Sigma rule pack: Windows persistence (T1547.*)",
            "Linux systemd unit drift detector",
        ],
        evidence_requirements=[
            "no real install commands recorded as executable",
            "detection draft + validation checklist",
        ],
        approval_gates=["blue-lead"],
        cli_commands=[
            "brage run detection_engineer --task '{\"ttp\":\"T1547\"}' --dry-run",
        ],
        references=[LOCKHEED_REF, ATTACK_REF],
        safety_class="simulation-only",
        requires_approval=True,
        source="lockheed",
    ),
    KillChainPhase(
        phase="command_and_control",
        order=6,
        title="Command and Control",
        description=(
            "Adversary establishes a channel for remote control of the implant."
        ),
        defensive_intent=(
            "Brown-agents does NOT stand up real C2. Defensive output is C2 "
            "detection coverage: known-bad domains, beaconing heuristics, "
            "proxy/egress anomalies."
        ),
        allowed_probes=[
            "virustotal_lookup",
            "memory_query (prior C2 indicators)",
        ],
        blocked_actions=[
            "stand-up of any real C2 channel",
            "domain fronting / DNS tunneling tooling",
            "encrypted-payload staging",
        ],
        detection_outputs=[
            "Sigma rule: periodic beacon to rare destination",
            "Suricata rule: known-bad-domain DNS pattern",
        ],
        evidence_requirements=[
            "blocked-list updates and rule version captured",
            "no live network traffic to attacker infra",
        ],
        approval_gates=["blue-lead"],
        cli_commands=[
            "brage run detection_engineer --task '{\"ttp\":\"T1071\"}' --dry-run",
        ],
        references=[LOCKHEED_REF, ATTACK_REF],
        safety_class="simulation-only",
        requires_approval=True,
        source="lockheed",
    ),
    KillChainPhase(
        phase="actions_on_objectives",
        order=7,
        title="Actions on Objectives",
        description=(
            "Adversary executes the goal (exfiltration, encryption, manipulation)."
        ),
        defensive_intent=(
            "Brown-agents does NOT exfiltrate, encrypt, or manipulate data. "
            "Defensive output is DLP/EDR detection drafting and tabletop response "
            "playbooks."
        ),
        allowed_probes=[
            "attack_lookup (T1041, T1486, T1565)",
            "memory_query (incident history)",
        ],
        blocked_actions=[
            "exfiltration automation",
            "data encryption for impact (T1486)",
            "data destruction (T1485)",
            "disk wipe (T1561)",
            "data manipulation (T1565)",
            "defacement (T1491)",
            "inhibit recovery (T1490)",
        ],
        detection_outputs=[
            "Sigma rule: anomalous outbound volume / staging",
            "Incident response runbook draft",
        ],
        evidence_requirements=[
            "tabletop record only",
            "always-blocked TTPs refused even with scope",
        ],
        approval_gates=["case-owner", "blue-lead"],
        cli_commands=[
            "brage run incident_triage --task '{\"scenario\":\"exfil\"}' --dry-run",
        ],
        references=[LOCKHEED_REF, ATTACK_REF],
        safety_class="simulation-only",
        requires_approval=True,
        source="lockheed",
    ),
    KillChainPhase(
        phase="monetization",
        order=8,
        title="Monetization",
        description=(
            "Adversary converts the breach into financial gain (ransomware, "
            "fraud, resale of access). Added by Microsoft's expanded model."
        ),
        defensive_intent=(
            "Brown-agents does NOT model or assist monetization. Defensive output "
            "is fraud-monitoring coverage, ransomware response readiness, and "
            "tabletop crisis-comms planning."
        ),
        allowed_probes=[
            "memory_query (prior fraud / ransomware cases)",
        ],
        blocked_actions=[
            "ransomware deployment or simulation that touches real data",
            "fraud automation",
            "monetization workflow assistance",
        ],
        detection_outputs=[
            "Ransomware-readiness checklist",
            "Crisis-comms playbook checklist",
            "Detection coverage for ransom note dropper patterns",
        ],
        evidence_requirements=[
            "tabletop record only",
            "exec-level approval if scenario involves customer data",
        ],
        approval_gates=["case-owner", "exec-sponsor"],
        cli_commands=[
            "brage run incident_triage --task '{\"scenario\":\"ransomware-readiness\"}' --dry-run",
            "brage skills run report.pdf.audit",
        ],
        references=[MICROSOFT_REF, ATTACK_REF],
        safety_class="simulation-only",
        requires_approval=True,
        source="microsoft",
    ),
]


def list_phases() -> list[dict[str, Any]]:
    return [p.to_dict() for p in CKC_PHASES]


def get_phase(phase_id: str) -> KillChainPhase | None:
    for p in CKC_PHASES:
        if p.phase == phase_id:
            return p
    return None


def plan_for(*, phase: str, target: str, scope_path: str | None = None) -> dict[str, Any]:
    """Produce a defensive CKC plan for a phase (or 'all').

    The returned dict is JSON-serializable and consumed by both the CLI and
    the ``ckc.plan`` skill.
    """
    if phase == "all":
        phases = list(CKC_PHASES)
    else:
        p = get_phase(phase)
        if p is None:
            raise ValueError(f"unknown CKC phase: {phase}")
        phases = [p]

    blocked: list[str] = []
    gates: list[str] = []
    safety_notes: list[str] = [
        "Lockheed original model = 7 phases (Reconnaissance..Actions on Objectives).",
        "Microsoft expanded version = 8 phases adding Monetization.",
        "Brown-agents NEVER performs offensive actions; the 'simulation-only' "
        "phases produce detection / tabletop output only.",
    ]
    if scope_path:
        safety_notes.append(f"Active phases re-validate scope at: {scope_path}")
    rendered_phases: list[dict[str, Any]] = []
    for p in phases:
        rendered_phases.append(
            {
                "phase": p.phase,
                "order": p.order,
                "title": p.title,
                "defensive_intent": p.defensive_intent,
                "allowed_probes": list(p.allowed_probes),
                "blocked_actions": list(p.blocked_actions),
                "detection_outputs": list(p.detection_outputs),
                "evidence_requirements": list(p.evidence_requirements),
                "approval_gates": list(p.approval_gates),
                "cli": [c.replace("<domain>", target).replace("<lab-url>", target) for c in p.cli_commands],
                "safety_class": p.safety_class,
                "requires_approval": p.requires_approval,
                "source": p.source,
                "references": list(p.references),
            }
        )
        blocked.extend(p.blocked_actions)
        gates.extend(p.approval_gates)
    return {
        "model": "lockheed-7+microsoft-monetization=8",
        "target": target,
        "phase_count": len(rendered_phases),
        "phases": rendered_phases,
        "blocked_actions": sorted(set(blocked)),
        "approval_gates": sorted(set(gates)),
        "safety_notes": safety_notes,
        "references": [LOCKHEED_REF, MICROSOFT_REF, ATTACK_REF],
    }


OPERATION_TO_PHASES: dict[str, list[PhaseId]] = {
    "osint": ["reconnaissance"],
    "validation": ["reconnaissance", "delivery"],
    "triage": [
        "delivery",
        "exploitation",
        "installation",
        "command_and_control",
        "actions_on_objectives",
        "monetization",
    ],
    "purple": [
        "reconnaissance",
        "weaponization",
        "delivery",
        "exploitation",
        "installation",
        "command_and_control",
        "actions_on_objectives",
    ],
}


def map_operation(operation: str) -> dict[str, Any]:
    """Map a Brown-agents operation name to its relevant CKC phases."""
    if operation not in OPERATION_TO_PHASES:
        raise ValueError(
            f"unknown operation '{operation}'; valid: {sorted(OPERATION_TO_PHASES.keys())}"
        )
    phase_ids = OPERATION_TO_PHASES[operation]
    return {
        "operation": operation,
        "phases": [get_phase(p).to_dict() for p in phase_ids if get_phase(p) is not None],
        "phase_ids": list(phase_ids),
        "references": [LOCKHEED_REF, MICROSOFT_REF],
    }
