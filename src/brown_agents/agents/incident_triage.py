"""incident_triage agent: timeline + severity + containment checklist."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket


class IncidentTriage(BaseAgent):
    name = "incident_triage"
    role = "Reconstruct timelines, score severity, recommend containment."
    safety_profile = "defensive"
    allowed_tools = ["memory_retriever", "ioc_enrich_public"]
    memory_collections = ["threat_intel", "case_history"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        alerts = payload.get("alerts", [])
        if not alerts:
            return self.refuse(packet, "no alerts provided")

        timeline = sorted(alerts, key=lambda a: a.get("ts", ""))
        severity = _score_severity(alerts)
        iocs = _collect_iocs(alerts)
        attack_mapping = sorted({a.get("technique") for a in alerts if a.get("technique")})

        containment = [
            "Isolate affected hosts from production segments.",
            "Rotate credentials of compromised principals (defensive baseline).",
            "Block confirmed C2 IOCs at egress.",
            "Preserve volatile artifacts before remediation.",
        ]

        return self.ok(
            packet,
            {
                "timeline": timeline,
                "severity": severity,
                "iocs": iocs,
                "attack_mapping": attack_mapping,
                "containment_checklist": containment,
                "case_id": packet.task.case_id,
            },
        )


def _score_severity(alerts: list[dict]) -> str:
    score = sum(int(a.get("score", 1)) for a in alerts)
    if score >= 20:
        return "critical"
    if score >= 10:
        return "high"
    if score >= 5:
        return "medium"
    return "low"


def _collect_iocs(alerts: list[dict]) -> list[str]:
    out: set[str] = set()
    for a in alerts:
        for v in a.get("iocs", []) or []:
            out.add(str(v))
    return sorted(out)
