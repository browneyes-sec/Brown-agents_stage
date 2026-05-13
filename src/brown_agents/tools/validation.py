"""Authorized validation/probe planners.

These planners produce non-destructive, scope-required plans. They never
execute commands. Default mode is dry-run; switching to authorized requires a
valid `RedTeamScope` token attached to the DTP packet and explicit approval.

What you will NOT find here:

  * exploit chains
  * data exfiltration (`--dump`, `--dump-all`, `--os-shell`, …)
  * credential dumping
  * persistence/lateral movement helpers
  * AV/EDR evasion flags
"""
from __future__ import annotations

from typing import Any

from ..dtp.schema import DTPTaskPacket
from .base import BaseTool, ToolPlan

_DEFAULT_RATE = "polite"


def _target(params: dict[str, Any]) -> str:
    return str(params.get("target") or params.get("host") or params.get("url") or "<target>")


def _safety_baseline() -> list[str]:
    return [
        "Confirm target is in scope before any execution.",
        "Default to dry-run; run live only with documented approval.",
        "Throttle requests; do not bypass WAF/IDS.",
        "Do NOT enable destructive, dump, exploit, or evasion flags.",
    ]


class NmapPlannerTool(BaseTool):
    name = "nmap_planner"
    category = "validation"
    description = "Plan a polite, defensive Nmap scan against in-scope hosts."
    safety_class = "active_dry_run"
    requires_scope = True
    references = ["https://nmap.org/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        target = _target(params)
        ports = params.get("ports", "top1000")
        ports_flag = "--top-ports 1000" if ports == "top1000" else f"-p {ports}"
        rate = params.get("rate", _DEFAULT_RATE)
        timing = {"polite": "-T2", "normal": "-T3"}.get(rate, "-T2")
        return ToolPlan(
            commands=[
                f"nmap -sV -Pn {timing} {ports_flag} --max-retries 1 "
                f"--script=banner,ssl-cert -oA nmap_{target} {target}"
            ],
            rationale=(
                "Service-version sweep for attack-surface inventory. No NSE exploit "
                "scripts, no aggressive timing."
            ),
            references=list(self.references),
            safety_notes=_safety_baseline()
            + [
                "Explicitly excluded: --script=vuln, exploit, brute, intrusive categories.",
            ],
        )


class ZapBaselineTool(BaseTool):
    name = "zap_baseline"
    category = "validation"
    description = "OWASP ZAP baseline (non-intrusive passive web scan)."
    safety_class = "active_dry_run"
    requires_scope = True
    references = ["https://www.zaproxy.org/docs/docker/baseline-scan/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        url = _target(params)
        return ToolPlan(
            commands=[
                f"zap-baseline.py -t {url} -m 5 -d -I -r zap_baseline_report.html"
            ],
            rationale="ZAP baseline performs passive checks against a target URL.",
            references=list(self.references),
            safety_notes=_safety_baseline()
            + [
                "Baseline is passive; do not switch to full active scan without approval.",
            ],
        )


class NiktoBaselineTool(BaseTool):
    name = "nikto_baseline"
    category = "validation"
    description = "Nikto plan for known-misconfiguration checks (non-destructive)."
    safety_class = "active_dry_run"
    requires_scope = True
    references = ["https://github.com/sullo/nikto"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        host = _target(params)
        return ToolPlan(
            commands=[
                f"nikto -h {host} -Tuning x6 -maxtime 5m -Format json "
                f"-output nikto_{host}.json"
            ],
            rationale="Surface misconfigurations and missing headers; exclude intrusive tunings.",
            references=list(self.references),
            safety_notes=_safety_baseline()
            + ["Tuning 'x6' disables denial-of-service and bruteforce categories."],
        )


class FfufPlannerTool(BaseTool):
    name = "ffuf_planner"
    category = "validation"
    description = "Plan a content-discovery fuzz with conservative rate limits."
    safety_class = "active_dry_run"
    requires_scope = True
    references = ["https://github.com/ffuf/ffuf"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        url = _target(params)
        wordlist = params.get("wordlist", "/usr/share/wordlists/dirb/common.txt")
        rate = int(params.get("rate", 20))
        return ToolPlan(
            commands=[
                f"ffuf -u {url}/FUZZ -w {wordlist} -rate {rate} -mc 200,204,301,302,401,403 "
                f"-of json -o ffuf_results.json"
            ],
            rationale="Content discovery against authorized endpoints with low concurrency.",
            references=list(self.references),
            safety_notes=_safety_baseline()
            + ["Keep rate <=20 rps; abort on 429/503; avoid login endpoints."],
        )


class SqlmapPlannerTool(BaseTool):
    name = "sqlmap_planner"
    category = "validation"
    description = (
        "Plan a SQL-injection detection probe. Detection only — never dump/exploit."
    )
    safety_class = "active_dry_run"
    requires_scope = True
    references = ["https://sqlmap.org/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        url = _target(params)
        return ToolPlan(
            commands=[
                # Detection only, low risk/level, no --dump, no --os-shell, no --batch evasion.
                f"sqlmap -u '{url}' --batch --risk=1 --level=1 --technique=B "
                "--smart --crawl=0 --output-dir=./sqlmap_out"
            ],
            rationale=(
                "Confirm presence/absence of injection points so detection rules can be "
                "validated. Output is constrained to detection metadata."
            ),
            references=list(self.references),
            safety_notes=_safety_baseline()
            + [
                "FORBIDDEN flags here: --dump, --dump-all, --os-shell, --os-pwn, --sql-shell, "
                "--passwords, --tamper=*, --random-agent for evasion.",
                "If injection is detected, hand off to the detection_engineer agent to produce "
                "a Sigma/SPL/KQL rule rather than escalating exploitation.",
            ],
        )
