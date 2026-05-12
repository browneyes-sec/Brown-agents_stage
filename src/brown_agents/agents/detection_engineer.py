"""detection_engineer agent: author/refine detection rules."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket


class DetectionEngineer(BaseAgent):
    name = "detection_engineer"
    role = "Author and refine Sigma/KQL/SPL/YARA detection rules."
    safety_profile = "defensive"
    allowed_tools = ["memory_retriever", "rule_lint", "attack_lookup"]
    memory_collections = ["detection_library", "hunt_findings"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        techniques = packet.task.technique_ids or payload.get("technique_ids", [])
        target = payload.get("target_siem", "sigma").lower()
        log_source = payload.get("log_source", "windows.process_creation")

        if not techniques:
            return self.refuse(
                packet,
                "missing technique_ids",
                alternative="Provide one or more ATT&CK technique IDs.",
            )
        if target not in ("sigma", "kql", "splunk", "yara"):
            return self.refuse(packet, f"unsupported target_siem {target}")

        rules = [_build_rule(t, target, log_source) for t in techniques]

        return self.ok(
            packet,
            {
                "rules": rules,
                "tuning_notes": [
                    "Run rules in detect-only mode for 7 days before alerting.",
                    "Confirm benchmark FP rate against ops baselines.",
                ],
            },
        )


def _build_rule(technique: str, target: str, log_source: str) -> dict[str, str]:
    if target == "sigma":
        return {
            "platform": "sigma",
            "id": f"sigma-{technique.lower()}-skeleton",
            "rule": (
                "title: Suspicious activity matching {t}\n"
                "id: <generate-uuid>\n"
                "status: experimental\n"
                "logsource:\n"
                f"  product: windows\n"
                f"  category: process_creation\n"
                "detection:\n"
                "  selection:\n"
                "    Image|endswith:\n"
                "      - '\\\\powershell.exe'\n"
                "    CommandLine|contains:\n"
                "      - '-enc'\n"
                "  condition: selection\n"
                "level: medium\n"
                "tags:\n"
                f"  - attack.{technique.lower()}\n"
            ).format(t=technique),
        }
    if target == "kql":
        return {
            "platform": "kql",
            "id": f"kql-{technique.lower()}",
            "rule": (
                f"// {technique} skeleton\n"
                "DeviceProcessEvents\n"
                "| where FileName =~ 'powershell.exe'\n"
                "| where ProcessCommandLine has_any ('-enc','FromBase64String')\n"
                "| project Timestamp, DeviceName, AccountName, ProcessCommandLine\n"
            ),
        }
    if target == "splunk":
        return {
            "platform": "splunk",
            "id": f"spl-{technique.lower()}",
            "rule": (
                f"index=edr sourcetype={log_source} "
                "process_name=powershell.exe (command_line=*-enc* OR command_line=*FromBase64String*) "
                "| stats count by host, user, command_line"
            ),
        }
    return {
        "platform": "yara",
        "id": f"yara-{technique.lower()}",
        "rule": (
            f"rule {technique.replace('.', '_')}_skeleton {{\n"
            "  meta:\n"
            f"    technique = \"{technique}\"\n"
            "  strings:\n"
            "    $s1 = \"FromBase64String\" ascii wide nocase\n"
            "  condition:\n"
            "    any of them\n"
            "}\n"
        ),
    }
