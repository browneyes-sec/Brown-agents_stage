"""Passive OSINT and enrichment tool plans.

These tools never invoke external services in this scaffold. They produce
human-reviewable plans (commands + rationale + reference URLs) so analysts
can run them under their own credentials and scope. Reference URLs are left
as placeholders where the user has not supplied an authoritative source.
"""
from __future__ import annotations

from typing import Any

from ..dtp.schema import DTPTaskPacket
from .base import BaseTool, ToolPlan


def _target(params: dict[str, Any]) -> str:
    return str(params.get("target") or params.get("domain") or params.get("ioc") or "<target>")


class AttackLookupTool(BaseTool):
    name = "attack_lookup"
    category = "osint"
    description = "Look up MITRE ATT&CK technique metadata (passive, public data)."
    safety_class = "passive"
    references = ["https://attack.mitre.org/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        technique = params.get("technique") or "T1059.001"
        return ToolPlan(
            commands=[f"attack-lookup --technique {technique}"],
            rationale="Resolve TTP description, data sources, detections, mitigations.",
            references=list(self.references),
            safety_notes=["Public MITRE data; no operational impact."],
        )


class TheHarvesterTool(BaseTool):
    name = "theharvester"
    category = "osint"
    description = "Passive subdomain/email enumeration via OSINT engines (theHarvester)."
    safety_class = "passive"
    references = ["https://github.com/laramies/theHarvester"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        domain = _target(params)
        sources = params.get("sources", "crtsh,bing,duckduckgo")
        return ToolPlan(
            commands=[
                f"theHarvester -d {domain} -b {sources} -l 200 -f harvest_{domain}.html"
            ],
            rationale="Passive recon — uses public search/CT-log sources only.",
            references=list(self.references),
            safety_notes=[
                "No active probes against target infrastructure.",
                "Confirm target authorization before publishing results.",
            ],
        )


class SpiderFootScanTool(BaseTool):
    name = "spiderfoot"
    category = "osint"
    description = "OSINT correlation graph (SpiderFoot) — passive modules only."
    safety_class = "passive"
    references = ["https://www.spiderfoot.net/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        target = _target(params)
        return ToolPlan(
            commands=[
                f"spiderfoot -s {target} -m sfp_dnsresolve,sfp_crt,sfp_whois,sfp_shodan -q"
            ],
            rationale="Aggregate passive intelligence; restrict to non-intrusive modules.",
            references=list(self.references),
            safety_notes=[
                "Disable any intrusive modules (e.g. portscan).",
                "Respect rate limits of upstream OSINT providers.",
            ],
        )


class ShodanLookupTool(BaseTool):
    name = "shodan_lookup"
    category = "osint"
    description = "Query Shodan for previously-indexed services (no scanning)."
    safety_class = "passive"
    references = ["https://www.shodan.io/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        target = _target(params)
        return ToolPlan(
            commands=[f"shodan host {target}"],
            rationale="Read-only lookup of Shodan's cached observations.",
            references=list(self.references),
            safety_notes=["No traffic is sent to the target."],
        )


class CensysLookupTool(BaseTool):
    name = "censys_lookup"
    category = "osint"
    description = "Censys search for previously-indexed hosts/certs."
    safety_class = "passive"
    references = ["https://search.censys.io/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        q = params.get("query") or f"ip:{_target(params)}"
        return ToolPlan(
            commands=[f"censys search '{q}' --index-type hosts --pages 1"],
            rationale="Read-only OSINT search.",
            references=list(self.references),
        )


class SecurityTrailsLookupTool(BaseTool):
    name = "securitytrails_lookup"
    category = "osint"
    description = "Historical DNS / subdomain history (SecurityTrails)."
    safety_class = "passive"
    references = ["https://securitytrails.com/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        domain = _target(params)
        return ToolPlan(
            commands=[f"securitytrails domain {domain} --type history"],
            rationale="Passive historical DNS enrichment.",
            references=list(self.references),
        )


class BuiltWithLookupTool(BaseTool):
    name = "builtwith_lookup"
    category = "osint"
    description = "Technology fingerprint via BuiltWith (passive)."
    safety_class = "passive"
    references = ["https://builtwith.com/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        domain = _target(params)
        return ToolPlan(
            commands=[f"builtwith {domain}"],
            rationale="Identify likely web stack to inform detection coverage.",
            references=list(self.references),
        )


class WhoisLookupTool(BaseTool):
    name = "whois_lookup"
    category = "osint"
    description = "WHOIS registration metadata (public)."
    safety_class = "passive"
    references = ["https://www.iana.org/whois"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        target = _target(params)
        return ToolPlan(
            commands=[f"whois {target}"],
            rationale="Establish registrar/age/ownership context.",
            references=list(self.references),
        )


class VirusTotalLookupTool(BaseTool):
    name = "virustotal_lookup"
    category = "osint"
    description = "VirusTotal reputation for hash/url/domain/ip."
    safety_class = "passive"
    references = ["https://www.virustotal.com/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        ioc = _target(params)
        return ToolPlan(
            commands=[f"vt-cli lookup {ioc}"],
            rationale="Reputation enrichment for IOC triage.",
            references=list(self.references),
            safety_notes=[
                "Do not submit private samples to public VT without authorization.",
            ],
        )


class HibpCheckTool(BaseTool):
    name = "hibp_check"
    category = "osint"
    description = "HaveIBeenPwned breach exposure lookup for owned domains/emails."
    safety_class = "passive"
    references = ["https://haveibeenpwned.com/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        ident = _target(params)
        return ToolPlan(
            commands=[f"hibp-cli account {ident}"],
            rationale="Identify prior exposure to inform credential-rotation workflows.",
            references=list(self.references),
            safety_notes=["Only query identities you own or are authorized to assess."],
        )


class CveLookupTool(BaseTool):
    name = "cve_lookup"
    category = "osint"
    description = "Lookup CVE metadata via NVD."
    safety_class = "passive"
    references = ["https://nvd.nist.gov/"]

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        cve = params.get("cve") or "CVE-0000-0000"
        return ToolPlan(
            commands=[f"nvd-cli search --cve {cve}"],
            rationale="Resolve CVE details for prioritization and detection mapping.",
            references=list(self.references),
        )
