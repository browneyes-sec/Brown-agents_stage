"""`bagents` — the top-level CLI for Brown-agents_stage.

Run with `python -m cli.bagents <command> [args]`.

The CLI dispatches into the package via `OpenClawAdapter`. It cannot bypass
`RedTeamScope` or the audit log — those live in the library.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Make `src/` importable when the package isn't installed (dev convenience).
_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC = _REPO_ROOT / "src"
if _SRC.exists() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from brown_agents.config import load_settings  # noqa: E402
from brown_agents.governance.audit import AuditLog  # noqa: E402
from brown_agents.memory.chroma_client import ChromaMemoryClient  # noqa: E402
from brown_agents.orchestrator.openclaw_adapter import OpenClawAdapter  # noqa: E402


def _build_adapter() -> OpenClawAdapter:
    s = load_settings()
    memory = ChromaMemoryClient(
        env=s.env,
        tenant=s.tenant,
        persist_dir=str(s.chroma.persist_dir) if s.chroma.persist_dir else None,
        host=s.chroma.host,
        port=s.chroma.port,
    )
    audit = AuditLog(s.governance.audit_log_path)
    return OpenClawAdapter(
        endpoint=s.openclaw.endpoint,
        api_key=s.openclaw.api_key,
        memory=memory,
        audit=audit,
        env=s.env,
        tenant=s.tenant,
    )


def _print(payload: Any) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))


def _emit_results(results: list) -> int:
    out = [
        {
            "agent": r.agent,
            "status": r.status,
            "trace_id": r.trace_id,
            "reason": r.reason,
            "output": r.output,
        }
        for r in results
    ]
    _print(out)
    return 0 if all(r.status == "ok" for r in results) else 2


def cmd_hunt(args: argparse.Namespace) -> int:
    adapter = _build_adapter()
    results = adapter.run(
        task_kind="hunt",
        payload={
            "technique_ids": args.technique,
            "timeframe": args.timeframe,
            "telemetry_sources": args.telemetry,
        },
        case_id=args.case,
        classification=args.classification,
        tlp=args.tlp,
    )
    return _emit_results(results)


def cmd_detect(args: argparse.Namespace) -> int:
    adapter = _build_adapter()
    results = adapter.run(
        task_kind="detect",
        payload={
            "technique_ids": args.technique,
            "target_siem": args.target,
            "log_source": args.log_source,
        },
        case_id=args.case,
        classification=args.classification,
        tlp=args.tlp,
    )
    return _emit_results(results)


def cmd_triage(args: argparse.Namespace) -> int:
    adapter = _build_adapter()
    alerts_path = Path(args.alerts)
    if not alerts_path.exists():
        print(f"alerts file not found: {alerts_path}", file=sys.stderr)
        return 2
    alerts = json.loads(alerts_path.read_text())
    results = adapter.run(
        task_kind="triage",
        payload={"alerts": alerts},
        case_id=args.case,
        classification=args.classification,
        tlp=args.tlp,
    )
    return _emit_results(results)


def cmd_report(args: argparse.Namespace) -> int:
    adapter = _build_adapter()
    results = adapter.run(
        task_kind="report",
        payload={
            "audience": args.audience,
            "summary": args.summary or "",
            "findings": args.finding or [],
        },
        case_id=args.case,
        classification=args.classification,
        tlp=args.tlp,
    )
    return _emit_results(results)


def cmd_version(_: argparse.Namespace) -> int:
    from brown_agents import __version__

    _print({"brown_agents": __version__})
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bagents",
        description=(
            "Defensive cybersecurity MAF CLI. All commands run through the same safety "
            "gates as the library. No `--skip-safety` flag exists; do not add one."
        ),
    )
    p.add_argument("--classification", default="internal",
                   choices=["public", "internal", "restricted"])
    p.add_argument("--tlp", default="amber", choices=["white", "green", "amber", "red"])

    sub = p.add_subparsers(dest="cmd", required=True)

    h = sub.add_parser("hunt", help="Run a hypothesis-driven threat hunt (read-only).")
    h.add_argument("--technique", action="append", required=True,
                   help="ATT&CK technique ID, repeatable (e.g. --technique T1059.001).")
    h.add_argument("--timeframe", default="last_24h")
    h.add_argument("--telemetry", action="append", default=[],
                   help="Telemetry source, repeatable: edr, siem, dns, ...")
    h.add_argument("--case", default=None)
    h.set_defaults(func=cmd_hunt)

    d = sub.add_parser("detect", help="Author a detection rule (Sigma/KQL/Splunk/YARA).")
    d.add_argument("--technique", action="append", required=True)
    d.add_argument("--target", default="sigma", choices=["sigma", "kql", "splunk", "yara"])
    d.add_argument("--log-source", dest="log_source", default="windows.process_creation")
    d.add_argument("--case", default=None)
    d.set_defaults(func=cmd_detect)

    t = sub.add_parser("triage", help="Triage an incident from a JSON alerts file.")
    t.add_argument("--alerts", required=True, help="Path to alerts.json")
    t.add_argument("--case", default=None)
    t.set_defaults(func=cmd_triage)

    r = sub.add_parser("report", help="Generate a defensive report (SOC/IR/exec).")
    r.add_argument("--audience", choices=["soc", "ir", "exec"], default="soc")
    r.add_argument("--summary", default=None)
    r.add_argument("--finding", action="append", default=[])
    r.add_argument("--case", default=None)
    r.set_defaults(func=cmd_report)

    v = sub.add_parser("version", help="Print the framework version.")
    v.set_defaults(func=cmd_version)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
