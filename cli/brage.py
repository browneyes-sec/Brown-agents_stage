"""`brage` — top-level Brown-agents CLI.

Surface:

  brage agents list [--json]
  brage agents suite assess --operation {osint|validation|triage|purple|ckc|audit}

  brage run <agent-or-suite> --task <text|@file.json>
            [--scope <path>] [--case <id>] [--dry-run]
            [--classification ...] [--tlp ...]

  brage tools list [--category osint|validation|management|mcp|memory|report]
  brage tools plan <tool> --target <target>
                          [--scope <path>] [--param key=value]...

  brage skills list [--category ...] [--capability ...]
  brage skills validate <name> [--param key=value]...
  brage skills run <name> [--param key=value]... [--approve]
  brage skills compose <name1> <name2> ...

  brage ckc phases
  brage ckc plan --phase {reconnaissance|...|monetization|all} --target <target>
                 [--scope <path>] [--dry-run]
  brage ckc map --operation {osint|validation|triage|purple}

  brage workflows schedule --agent <agent> --cron "..." [--dry-run]
  brage notify email --to <addr,addr> --subject <s> [--body <text>] [--dry-run]
  brage reports audit --format pdf [--title <t>] [--audience audit] [--dry-run]

  brage mcp manifest
  brage mcp serve --stdio

  brage version

Every command flows through DTP packets and the library's safety gates. There
is no `--skip-safety` flag.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC = _REPO_ROOT / "src"
if _SRC.exists() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from brown_agents import __version__  # noqa: E402
from brown_agents.agents import AGENT_REGISTRY  # noqa: E402
from brown_agents.agents.manifest import load_all_manifests  # noqa: E402
from brown_agents.config import load_settings  # noqa: E402
from brown_agents.dtp.packet import build_task_packet  # noqa: E402
from brown_agents.dtp.schema import DTPTaskPacket  # noqa: E402
from brown_agents.governance.audit import AuditLog  # noqa: E402
from brown_agents.killchain import list_phases as ckc_list_phases  # noqa: E402
from brown_agents.killchain import map_operation as ckc_map_operation  # noqa: E402
from brown_agents.killchain import plan_for as ckc_plan_for  # noqa: E402
from brown_agents.management import (  # noqa: E402
    SuiteAssessor,
    SuiteRunner,
    available_operations,
    default_suites,
)
from brown_agents.mcp import (  # noqa: E402
    McpStdioServer,
    build_manifest,
    manifest_to_json,
)
from brown_agents.skills import default_skill_registry  # noqa: E402
from brown_agents.tools.registry import default_registry  # noqa: E402


def _emit(payload: Any) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))


def _load_task_value(task_arg: str | None) -> dict[str, Any]:
    if not task_arg:
        return {}
    if task_arg.startswith("@"):
        return json.loads(Path(task_arg[1:]).read_text())
    try:
        return json.loads(task_arg)
    except json.JSONDecodeError:
        return {"text": task_arg}


def _parse_params(pairs: list[str] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for raw in pairs or []:
        if "=" not in raw:
            raise SystemExit(f"--param expects key=value, got: {raw}")
        k, v = raw.split("=", 1)
        out[k.strip()] = v.strip()
    return out


# ---------- agents ----------


def cmd_agents_list(args: argparse.Namespace) -> int:
    manifests = load_all_manifests(load_settings().manifests_dir)
    payload = {
        name: {
            "role": m.role,
            "description": m.description,
            "safety_profile": m.safety_profile,
            "allowed_tools": m.allowed_tools,
            "memory_collections": m.memory_collections,
        }
        for name, m in manifests.items()
    }
    _emit(payload)
    return 0


def cmd_agents_suite_assess(args: argparse.Namespace) -> int:
    assessor = SuiteAssessor()
    try:
        assessment = assessor.assess(args.operation)
    except ValueError as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    _emit(
        {
            "operation": assessment.operation,
            "primary": _suite_to_dict(assessment.primary),
            "alternatives": [_suite_to_dict(s) for s in assessment.alternatives],
            "notes": assessment.notes,
        }
    )
    return 0


def _suite_to_dict(s) -> dict[str, Any]:
    return {
        "name": s.name,
        "operation": s.operation,
        "description": s.description,
        "agents": list(s.agents),
        "tools": list(s.tools),
        "safety_profile": s.safety_profile,
        "default_execution_mode": s.default_execution_mode,
        "rationale": s.rationale,
        "references": list(s.references),
    }


# ---------- run ----------


def cmd_run(args: argparse.Namespace) -> int:
    payload = _load_task_value(args.task)
    target = args.target_name
    suites = default_suites()
    is_suite = target in suites
    if not is_suite and target not in AGENT_REGISTRY and target not in available_operations():
        print(
            json.dumps(
                {
                    "error": f"unknown agent or suite '{target}'",
                    "agents": sorted(AGENT_REGISTRY.keys()),
                    "suites": sorted(suites.keys()),
                    "operations": available_operations(),
                }
            ),
            file=sys.stderr,
        )
        return 1

    # Resolve to a suite spec when possible; otherwise wrap a single agent.
    if target in available_operations() or is_suite:
        suite = suites[target]
    else:
        # Single-agent: synthesize a one-tool, one-agent suite.
        from brown_agents.management.assessor import SuiteSpec

        suite = SuiteSpec(
            operation="triage",
            name=f"single_agent::{target}",
            description=f"Direct invocation of {target}",
            agents=[target],
            tools=[],
            safety_profile="defensive",
            default_execution_mode="human_review",
            rationale="Single-agent invocation requested via CLI.",
        )

    packet = _build_packet_for_run(args, payload, suite)
    runner = SuiteRunner()
    result = runner.run(suite=suite, packet=packet, dry_run=args.dry_run)
    _emit(result.to_dict())
    if result.refused:
        return 3
    return 0 if all(r.status == "ok" for r in result.agent_results) else 2


def _build_packet_for_run(args, payload, suite) -> DTPTaskPacket:
    technique_ids = list(payload.get("technique_ids") or args.technique or [])
    target_keys = list(payload.get("target_keys") or args.target_key or [])
    return build_task_packet(
        kind=_kind_for_suite(suite.operation, suite.tools),
        title=f"run::{suite.name}",
        description=payload.get("description", f"CLI invocation of {suite.name}"),
        requested_by=args.actor,
        payload=payload,
        classification=args.classification,
        tlp=args.tlp,
        case_id=args.case,
        safety_profile=suite.safety_profile,
        execution_mode="dry_run" if args.dry_run else suite.default_execution_mode,
        technique_ids=technique_ids,
        target_keys=target_keys,
    )


def _kind_for_suite(operation: str, tools: list[str]) -> str:
    if operation == "osint":
        return "osint.enrich"
    if operation == "validation":
        return "validation.plan"
    if operation == "triage":
        return "triage"
    if operation == "purple":
        return "purple.exercise"
    if operation == "ckc":
        return "ckc.plan"
    if operation == "audit":
        return "audit.blueprint"
    return "tool.invoke"


# ---------- tools ----------


def cmd_tools_list(args: argparse.Namespace) -> int:
    reg = default_registry()
    rows = reg.describe_all()
    if args.category:
        rows = [r for r in rows if r["category"] == args.category]
    _emit(rows)
    return 0


def cmd_tools_plan(args: argparse.Namespace) -> int:
    reg = default_registry()
    tool = reg.get(args.tool)
    if tool is None:
        print(json.dumps({"error": f"unknown tool: {args.tool}"}), file=sys.stderr)
        return 1
    params = _parse_params(args.param)
    if args.target:
        params.setdefault("target", args.target)

    packet = build_task_packet(
        kind="tool.invoke",
        title=f"plan::{tool.name}",
        description=f"CLI plan for tool {tool.name}",
        requested_by=args.actor,
        payload=params,
        classification=args.classification,
        tlp=args.tlp,
        safety_profile="redteam-scoped" if tool.requires_scope else "defensive",
        execution_mode="dry_run",
        target_keys=[args.target] if args.target else [],
    )
    # Always plan; never run live from this subcommand.
    plan = tool.plan(params, packet)
    _emit(
        {
            "name": tool.name,
            "safety_class": tool.safety_class,
            "requires_scope": tool.requires_scope,
            "plan": {
                "commands": list(plan.commands),
                "rationale": plan.rationale,
                "references": list(plan.references),
                "safety_notes": list(plan.safety_notes),
            },
            "packet": packet.to_dict(),
        }
    )
    return 0


# ---------- mcp ----------


def cmd_mcp_manifest(args: argparse.Namespace) -> int:
    manifest = build_manifest()
    print(manifest_to_json(manifest))
    return 0


def cmd_mcp_serve(args: argparse.Namespace) -> int:
    if not args.stdio:
        print(
            json.dumps({"error": "only --stdio transport is supported in this scaffold"}),
            file=sys.stderr,
        )
        return 1
    server = McpStdioServer()
    return int(server.serve_forever())


# ---------- skills ----------


def cmd_skills_list(args: argparse.Namespace) -> int:
    reg = default_skill_registry()
    rows = reg.describe_all()
    if args.category:
        rows = [r for r in rows if r.get("category") == args.category]
    if args.capability:
        rows = [r for r in rows if args.capability in r.get("capabilities", [])]
    _emit(rows)
    return 0


def cmd_skills_validate(args: argparse.Namespace) -> int:
    reg = default_skill_registry()
    skill = reg.get(args.name)
    if skill is None:
        print(json.dumps({"error": f"unknown skill: {args.name}"}), file=sys.stderr)
        return 1
    params = _parse_params(args.param)
    errors = skill.validate(params)
    _emit(
        {
            "name": skill.name,
            "version": skill.version,
            "valid": not errors,
            "errors": errors,
            "manifest": skill.manifest().to_dict(),
        }
    )
    return 0 if not errors else 2


def cmd_skills_run(args: argparse.Namespace) -> int:
    reg = default_skill_registry()
    skill = reg.get(args.name)
    if skill is None:
        print(json.dumps({"error": f"unknown skill: {args.name}"}), file=sys.stderr)
        return 1
    params = _parse_params(args.param)
    packet = build_task_packet(
        kind="skill.invoke",
        title=f"skill::{skill.name}",
        description=f"CLI invocation of skill {skill.name}",
        requested_by=args.actor,
        payload=params,
        classification=args.classification,
        tlp=args.tlp,
        safety_profile=skill.manifest().safety_profile,
        execution_mode="dry_run",
    )
    result = skill.invoke(params, packet, approve=bool(args.approve))
    _emit(
        {
            "result": result.to_dict(),
            "packet": packet.to_dict(),
        }
    )
    return 0 if result.status == "ok" else (3 if result.status == "refused" else 2)


def cmd_skills_compose(args: argparse.Namespace) -> int:
    reg = default_skill_registry()
    missing = [n for n in args.names if reg.get(n) is None]
    if missing:
        print(json.dumps({"error": f"unknown skills: {missing}"}), file=sys.stderr)
        return 1
    params: dict[str, dict] = {}
    for raw in args.param or []:
        if ":" not in raw or "=" not in raw:
            raise SystemExit(f"--param expects skill:key=value, got: {raw}")
        sk, kv = raw.split(":", 1)
        k, v = kv.split("=", 1)
        params.setdefault(sk.strip(), {})[k.strip()] = v.strip()
    plan = reg.compose(args.names, params=params)
    packet = build_task_packet(
        kind="skill.compose",
        title=f"skill.compose::{'+'.join(args.names)}",
        description=f"Composed plan over {len(args.names)} skills",
        requested_by=args.actor,
        payload={"skills": list(args.names)},
        classification=args.classification,
        tlp=args.tlp,
        safety_profile="defensive",
        execution_mode="dry_run",
    )
    _emit({"plan": plan.to_dict(), "packet": packet.to_dict()})
    return 0


# ---------- ckc ----------


def cmd_ckc_phases(_: argparse.Namespace) -> int:
    _emit(ckc_list_phases())
    return 0


def cmd_ckc_plan(args: argparse.Namespace) -> int:
    try:
        plan = ckc_plan_for(phase=args.phase, target=args.target, scope_path=args.scope)
    except ValueError as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    packet = build_task_packet(
        kind="ckc.plan",
        title=f"ckc.plan::{args.phase}",
        description=f"CKC defensive plan for phase={args.phase} target={args.target}",
        requested_by=args.actor,
        payload={"phase": args.phase, "target": args.target},
        classification=args.classification,
        tlp=args.tlp,
        safety_profile="defensive",
        execution_mode="dry_run" if args.dry_run else "human_review",
    )
    _emit({"plan": plan, "packet": packet.to_dict()})
    return 0


def cmd_ckc_map(args: argparse.Namespace) -> int:
    try:
        mapping = ckc_map_operation(args.operation)
    except ValueError as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    _emit(mapping)
    return 0


# ---------- workflows ----------


def cmd_workflows_schedule(args: argparse.Namespace) -> int:
    reg = default_skill_registry()
    skill = reg.get("schedule.cron")
    if skill is None:
        print(json.dumps({"error": "schedule.cron skill missing"}), file=sys.stderr)
        return 1
    params = {"agent": args.agent, "cron": args.cron}
    packet = build_task_packet(
        kind="schedule.plan",
        title=f"schedule::{args.agent}",
        description=f"Plan a recurring run for {args.agent} ({args.cron!r})",
        requested_by=args.actor,
        payload=params,
        classification=args.classification,
        tlp=args.tlp,
        safety_profile="defensive",
        execution_mode="dry_run",
    )
    result = skill.invoke(params, packet)
    _emit({"result": result.to_dict(), "packet": packet.to_dict()})
    return 0 if result.status == "ok" else 3


# ---------- notify ----------


def cmd_notify_email(args: argparse.Namespace) -> int:
    reg = default_skill_registry()
    skill = reg.get("notify.email")
    if skill is None:
        print(json.dumps({"error": "notify.email skill missing"}), file=sys.stderr)
        return 1
    params = {"to": args.to, "subject": args.subject, "body": args.body or ""}
    packet = build_task_packet(
        kind="notify.plan",
        title=f"notify.email::{args.subject}",
        description="Plan an outbound email envelope (no delivery).",
        requested_by=args.actor,
        payload=params,
        classification=args.classification,
        tlp=args.tlp,
        safety_profile="defensive",
        execution_mode="dry_run",
    )
    result = skill.invoke(params, packet)
    _emit({"result": result.to_dict(), "packet": packet.to_dict()})
    return 0 if result.status == "ok" else 3


# ---------- reports ----------


def cmd_reports_audit(args: argparse.Namespace) -> int:
    if args.format != "pdf":
        print(json.dumps({"error": f"unsupported format: {args.format}"}), file=sys.stderr)
        return 2
    reg = default_skill_registry()
    skill = reg.get("report.pdf.audit")
    if skill is None:
        print(json.dumps({"error": "report.pdf.audit skill missing"}), file=sys.stderr)
        return 1
    params = {
        "title": args.title,
        "audience": args.audience,
        "case_id": args.case or "unspecified",
    }
    packet = build_task_packet(
        kind="audit.blueprint",
        title=f"reports.audit::{args.title}",
        description="Plan a defensive audit PDF (no file write).",
        requested_by=args.actor,
        payload=params,
        classification=args.classification,
        tlp=args.tlp,
        safety_profile="defensive",
        execution_mode="dry_run" if args.dry_run else "human_review",
    )
    result = skill.invoke(params, packet)
    _emit({"result": result.to_dict(), "packet": packet.to_dict()})
    return 0 if result.status == "ok" else 3


# ---------- version ----------


def cmd_version(_: argparse.Namespace) -> int:
    _emit({"brown_agents": __version__})
    return 0


# ---------- parser ----------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="brage",
        description=(
            "Brown-agents management CLI. Defensive cybersecurity MAF. "
            "No --skip-safety flag exists; do not add one."
        ),
    )
    p.add_argument("--classification", default="internal",
                   choices=["public", "internal", "restricted"])
    p.add_argument("--tlp", default="amber", choices=["white", "green", "amber", "red"])
    p.add_argument("--actor", default="cli-user", help="Identifier of the human running the command.")

    sub = p.add_subparsers(dest="cmd", required=True)

    # agents
    agents = sub.add_parser("agents", help="List and assess agent suites.")
    agents_sub = agents.add_subparsers(dest="agents_cmd", required=True)
    al = agents_sub.add_parser("list", help="List agents and manifests.")
    al.add_argument("--json", action="store_true", default=True)
    al.set_defaults(func=cmd_agents_list)

    suite = agents_sub.add_parser("suite", help="Suite operations.")
    suite_sub = suite.add_subparsers(dest="suite_cmd", required=True)
    sa = suite_sub.add_parser("assess", help="Assess a suite for an operation.")
    sa.add_argument("--operation", required=True, choices=available_operations())
    sa.set_defaults(func=cmd_agents_suite_assess)

    # run
    run = sub.add_parser("run", help="Run an agent or a suite.")
    run.add_argument("target_name", help="Suite name, operation, or single agent name.")
    run.add_argument("--task", default=None, help="JSON literal or @path/to/file.json")
    run.add_argument("--scope", default=None, help="RedTeamScope YAML path.")
    run.add_argument("--case", default=None)
    run.add_argument("--dry-run", action="store_true", default=False)
    run.add_argument("--technique", action="append", default=[])
    run.add_argument("--target-key", action="append", default=[])
    run.set_defaults(func=cmd_run)

    # tools
    tools = sub.add_parser("tools", help="Inspect/plan composable tools.")
    tools_sub = tools.add_subparsers(dest="tools_cmd", required=True)
    tl = tools_sub.add_parser("list", help="List tools.")
    tl.add_argument(
        "--category",
        default=None,
        choices=["osint", "validation", "management", "mcp", "memory", "report"],
    )
    tl.set_defaults(func=cmd_tools_list)

    tp = tools_sub.add_parser("plan", help="Render a dry-run plan for a tool.")
    tp.add_argument("tool", help="Tool name.")
    tp.add_argument("--target", default=None)
    tp.add_argument("--scope", default=None)
    tp.add_argument("--param", action="append", default=[],
                    help="key=value, repeatable.")
    tp.set_defaults(func=cmd_tools_plan)

    # mcp
    mcp = sub.add_parser("mcp", help="MCP readiness commands.")
    mcp_sub = mcp.add_subparsers(dest="mcp_cmd", required=True)
    mm = mcp_sub.add_parser("manifest", help="Print the MCP-compatible manifest.")
    mm.set_defaults(func=cmd_mcp_manifest)

    ms = mcp_sub.add_parser("serve", help="Serve over stdio (read-only stub).")
    ms.add_argument("--stdio", action="store_true", default=True)
    ms.set_defaults(func=cmd_mcp_serve)

    # skills
    skills = sub.add_parser("skills", help="Discover, validate, run, and compose skills.")
    skills_sub = skills.add_subparsers(dest="skills_cmd", required=True)
    sl = skills_sub.add_parser("list", help="List skills.")
    sl.add_argument("--category", default=None)
    sl.add_argument("--capability", default=None)
    sl.set_defaults(func=cmd_skills_list)

    sv = skills_sub.add_parser("validate", help="Validate skill inputs.")
    sv.add_argument("name")
    sv.add_argument("--param", action="append", default=[], help="key=value, repeatable.")
    sv.set_defaults(func=cmd_skills_validate)

    sr = skills_sub.add_parser("run", help="Render a skill's dry-run plan.")
    sr.add_argument("name")
    sr.add_argument("--param", action="append", default=[], help="key=value, repeatable.")
    sr.add_argument(
        "--approve",
        action="store_true",
        default=False,
        help="Request approval gate (still refuses without operator-side gate).",
    )
    sr.set_defaults(func=cmd_skills_run)

    sc = skills_sub.add_parser("compose", help="Compose multiple skills into one plan.")
    sc.add_argument("names", nargs="+", help="Skill names in order.")
    sc.add_argument(
        "--param",
        action="append",
        default=[],
        help="skill:key=value, repeatable.",
    )
    sc.set_defaults(func=cmd_skills_compose)

    # ckc
    ckc = sub.add_parser("ckc", help="Cyber Kill Chain mapping and planning.")
    ckc_sub = ckc.add_subparsers(dest="ckc_cmd", required=True)
    cp = ckc_sub.add_parser("phases", help="List the 8 CKC phases.")
    cp.set_defaults(func=cmd_ckc_phases)

    cplan = ckc_sub.add_parser("plan", help="Render a defensive CKC plan.")
    cplan.add_argument(
        "--phase",
        required=True,
        choices=[
            "reconnaissance",
            "weaponization",
            "delivery",
            "exploitation",
            "installation",
            "command_and_control",
            "actions_on_objectives",
            "monetization",
            "all",
        ],
    )
    cplan.add_argument("--target", required=True)
    cplan.add_argument("--scope", default=None)
    cplan.add_argument("--dry-run", action="store_true", default=True)
    cplan.set_defaults(func=cmd_ckc_plan)

    cmap = ckc_sub.add_parser("map", help="Map a Brown-agents operation to CKC phases.")
    cmap.add_argument(
        "--operation",
        required=True,
        choices=["osint", "validation", "triage", "purple"],
    )
    cmap.set_defaults(func=cmd_ckc_map)

    # workflows
    wf = sub.add_parser("workflows", help="Plan recurring agent workflows (no registration).")
    wf_sub = wf.add_subparsers(dest="workflows_cmd", required=True)
    ws = wf_sub.add_parser("schedule", help="Plan a recurring workflow.")
    ws.add_argument("--agent", required=True)
    ws.add_argument("--cron", required=True, help='Five-field cron, e.g. "0 6 * * *".')
    ws.add_argument("--dry-run", action="store_true", default=True)
    ws.set_defaults(func=cmd_workflows_schedule)

    # notify
    notify = sub.add_parser("notify", help="Plan outbound notifications (no delivery).")
    notify_sub = notify.add_subparsers(dest="notify_cmd", required=True)
    ne = notify_sub.add_parser("email", help="Plan an outbound email envelope.")
    ne.add_argument("--to", required=True, help="Comma-separated recipients, no wildcards.")
    ne.add_argument("--subject", required=True)
    ne.add_argument("--body", default=None)
    ne.add_argument("--dry-run", action="store_true", default=True)
    ne.set_defaults(func=cmd_notify_email)

    # reports
    reports = sub.add_parser("reports", help="Plan reports (no file write).")
    reports_sub = reports.add_subparsers(dest="reports_cmd", required=True)
    ra = reports_sub.add_parser("audit", help="Plan a defensive audit report.")
    ra.add_argument("--format", default="pdf", choices=["pdf"])
    ra.add_argument("--title", default="Defensive Audit Report")
    ra.add_argument("--audience", default="audit", choices=["soc", "ir", "exec", "audit"])
    ra.add_argument("--case", default=None)
    ra.add_argument("--dry-run", action="store_true", default=True)
    ra.set_defaults(func=cmd_reports_audit)

    # version
    v = sub.add_parser("version", help="Print the framework version.")
    v.set_defaults(func=cmd_version)

    return p


def _attach_audit(args: argparse.Namespace) -> AuditLog:
    settings = load_settings()
    return AuditLog(settings.governance.audit_log_path)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 2
    return int(func(args))


if __name__ == "__main__":
    raise SystemExit(main())
