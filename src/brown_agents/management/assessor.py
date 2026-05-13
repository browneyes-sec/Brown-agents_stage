"""Agent suite assessor.

Given a high-level operation, recommend an agent suite + tool bindings, with
safety classification and a rationale. Deterministic and rule-based so it is
predictable and auditable; an LLM can override later, but the default is
explainable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Operation = Literal["osint", "validation", "triage"]


OPERATION_DESCRIPTIONS: dict[str, str] = {
    "osint": "Passive OSINT / recon enrichment for threat-intel and case prep.",
    "validation": (
        "Authorized perimeter / web validation planning. Dry-run by default; "
        "active execution requires a signed RedTeamScope and second-approver."
    ),
    "triage": (
        "Defensive detection, triage, and reporting workflow over telemetry "
        "and alerts."
    ),
}


@dataclass
class SuiteSpec:
    operation: Operation
    name: str
    description: str
    agents: list[str]
    tools: list[str]
    safety_profile: Literal["defensive", "redteam-scoped"]
    default_execution_mode: Literal["dry_run", "human_review", "authorized"]
    rationale: str
    references: list[str] = field(default_factory=list)


@dataclass
class SuiteAssessment:
    operation: Operation
    primary: SuiteSpec
    alternatives: list[SuiteSpec] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def available_operations() -> list[str]:
    return ["osint", "validation", "triage"]


def default_suites() -> dict[str, SuiteSpec]:
    return {
        "osint": SuiteSpec(
            operation="osint",
            name="osint_enrichment",
            description=(
                "Passive enrichment of identifiers (domains, IPs, hashes, CVEs). "
                "Produces a consolidated intel packet for analyst review."
            ),
            agents=["memory_retriever", "threat_hunter", "report_writer"],
            tools=[
                "whois_lookup",
                "shodan_lookup",
                "censys_lookup",
                "securitytrails_lookup",
                "builtwith_lookup",
                "virustotal_lookup",
                "cve_lookup",
                "attack_lookup",
                "theharvester",
                "spiderfoot",
            ],
            safety_profile="defensive",
            default_execution_mode="human_review",
            rationale=(
                "All tools are passive (no traffic to target). Memory retriever "
                "pulls prior intel; threat_hunter shapes hypotheses; report_writer "
                "renders an analyst-facing summary."
            ),
            references=[
                "https://attack.mitre.org/",
                "https://www.shodan.io/",
                "https://search.censys.io/",
            ],
        ),
        "validation": SuiteSpec(
            operation="validation",
            name="authorized_validation_planning",
            description=(
                "Plan a scoped, non-destructive validation against owned/in-scope "
                "infrastructure. Emits dry-run command plans; live execution requires "
                "an authorized scope and second-approver."
            ),
            agents=["threat_hunter", "detection_engineer", "report_writer"],
            tools=[
                "nmap_planner",
                "zap_baseline",
                "nikto_baseline",
                "ffuf_planner",
                "sqlmap_planner",
                "scope_validate",
            ],
            safety_profile="redteam-scoped",
            default_execution_mode="dry_run",
            rationale=(
                "Each TTP planned here is paired with a detection counterpart by the "
                "detection_engineer. No tool here ships dump/exploit/persistence flags."
            ),
            references=[
                "https://nmap.org/",
                "https://www.zaproxy.org/docs/docker/baseline-scan/",
                "https://owasp.org/www-project-web-security-testing-guide/",
            ],
        ),
        "triage": SuiteSpec(
            operation="triage",
            name="defensive_triage_and_reporting",
            description=(
                "Alert-to-report flow: triage incoming alerts, draft detections for "
                "any uncovered TTPs, and render an audience-appropriate report."
            ),
            agents=[
                "incident_triage",
                "detection_engineer",
                "threat_hunter",
                "report_writer",
                "memory_retriever",
            ],
            tools=[
                "attack_lookup",
                "virustotal_lookup",
                "audit_tail",
                "manifest_dump",
                "memory_query",
            ],
            safety_profile="defensive",
            default_execution_mode="human_review",
            rationale=(
                "Read-only over telemetry. Containment recommendations come from "
                "incident_triage; detection_engineer fills gaps; report_writer formalizes."
            ),
        ),
    }


class SuiteAssessor:
    def __init__(self, suites: dict[str, SuiteSpec] | None = None) -> None:
        self._suites = suites or default_suites()

    def assess(self, operation: str) -> SuiteAssessment:
        if operation not in self._suites:
            raise ValueError(
                f"unknown operation '{operation}'; valid: {available_operations()}"
            )
        primary = self._suites[operation]
        alternatives = [s for k, s in self._suites.items() if k != operation]
        notes: list[str] = [OPERATION_DESCRIPTIONS[operation]]
        if primary.safety_profile == "redteam-scoped":
            notes.append(
                "REDTEAM-SCOPED: requires REDTEAM_SCOPE_FILE and second-approver gate."
            )
        if primary.default_execution_mode == "dry_run":
            notes.append("Default execution_mode=dry_run; live action requires opt-in.")
        return SuiteAssessment(
            operation=operation,  # type: ignore[arg-type]
            primary=primary,
            alternatives=alternatives,
            notes=notes,
        )
