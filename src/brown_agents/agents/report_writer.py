"""report_writer agent: render markdown reports for SOC/IR/exec audiences."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket

_AUDIENCES = {"soc", "ir", "exec"}


class ReportWriter(BaseAgent):
    name = "report_writer"
    role = "Produce SOC/IR/exec reports from upstream findings."
    safety_profile = "defensive"
    allowed_tools = ["memory_retriever"]
    memory_collections = ["hunt_findings", "case_history", "detection_library", "reports"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        audience = (payload.get("audience") or "soc").lower()
        if audience not in _AUDIENCES:
            return self.refuse(packet, f"unknown audience {audience}")
        findings = payload.get("findings", [])

        sections = [
            f"# Report — {audience.upper()}",
            f"_Case: {packet.task.case_id or 'n/a'}_",
            "",
            "## Summary",
            payload.get("summary", "Summary not provided."),
            "",
            "## Key findings",
        ]
        if findings:
            sections.extend(f"- {f}" for f in findings)
        else:
            sections.append("- (no findings supplied)")

        if audience == "ir":
            sections += ["", "## Containment & recovery", "- See incident_triage output."]
        if audience == "exec":
            sections += ["", "## Business impact", "- (analyst input required)"]

        sections += ["", "## Classification", f"- classification={packet.classification} tlp={packet.tlp}"]

        return self.ok(packet, {"markdown": "\n".join(sections), "audience": audience})
