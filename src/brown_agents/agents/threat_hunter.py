"""threat_hunter agent: hypothesis-driven hunts. Defensive only."""
from __future__ import annotations

from typing import Any

from .base import AgentResult, BaseAgent, ContextPacket


class ThreatHunter(BaseAgent):
    name = "threat_hunter"
    role = "Generate hypothesis-driven threat hunts over telemetry."
    safety_profile = "defensive"
    allowed_tools = ["memory_retriever", "attack_lookup"]
    memory_collections = ["threat_intel", "prior_hunts", "hunt_findings"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        techniques = packet.task.technique_ids or payload.get("technique_ids", [])
        timeframe = payload.get("timeframe", "last_24h")
        telemetry = payload.get("telemetry_sources", [])

        if not techniques:
            return self.refuse(
                packet,
                "missing technique_ids",
                alternative="Provide ATT&CK technique IDs to scope the hunt.",
            )

        hypotheses = [
            {
                "technique": t,
                "hypothesis": f"Adversary activity matching {t} present in {timeframe}.",
                "expected_evidence": _evidence_hints(t),
                "queries": _query_drafts(t, telemetry),
                "false_positive_notes": _fp_notes(t),
            }
            for t in techniques
        ]

        return self.ok(
            packet,
            {
                "hunt_plan": {
                    "case_id": packet.task.case_id,
                    "timeframe": timeframe,
                    "telemetry_sources": telemetry,
                    "hypotheses": hypotheses,
                }
            },
        )


def _evidence_hints(technique: str) -> list[str]:
    return [
        f"process creation events tagged {technique}",
        "anomalous parent-child process relationships",
        "command-line entropy / encoded payload indicators",
    ]


def _query_drafts(technique: str, telemetry: list[str]) -> list[dict[str, Any]]:
    drafts: list[dict[str, Any]] = []
    if "edr" in telemetry or not telemetry:
        drafts.append(
            {
                "platform": "kql",
                "query": (
                    "DeviceProcessEvents "
                    "| where Timestamp > ago(24h) "
                    f"| where AdditionalFields has '{technique}' "
                    "| summarize count() by DeviceName, FileName, ProcessCommandLine"
                ),
            }
        )
    if "siem" in telemetry:
        drafts.append(
            {
                "platform": "splunk",
                "query": (
                    f"index=edr earliest=-24h technique={technique} "
                    "| stats count by host, process_name, command_line"
                ),
            }
        )
    return drafts


def _fp_notes(technique: str) -> list[str]:
    return [
        "Exclude known administrative tooling baselines.",
        "Cross-reference scheduled-task and software-deployment windows.",
        f"Validate against prior_hunts collection for repeated FP patterns on {technique}.",
    ]
