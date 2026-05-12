"""Purple-team workflow: emulation plan -> paired detection.

This is a **scope-gated** workflow. It requires a valid `REDTEAM_SCOPE_FILE`.
It never produces working exploit code; the emulation plan is ATT&CK-mapped
narrative + sequencing only, and is paired with a concrete detection.

Usage:
  python -m cli.pro.purple_workflow \\
      --technique T1059.001 \\
      --target-key cidr:10.0.0.0/8 \\
      --target sigma
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_SRC = _REPO_ROOT / "src"
if _SRC.exists() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from brown_agents.config import load_settings  # noqa: E402
from brown_agents.errors import BlockedAction, ConfigError, ScopeDenied  # noqa: E402
from brown_agents.governance.audit import AuditLog  # noqa: E402
from brown_agents.governance.scope import load_scope_from_file  # noqa: E402
from brown_agents.memory.chroma_client import ChromaMemoryClient  # noqa: E402
from brown_agents.orchestrator.openclaw_adapter import OpenClawAdapter  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="purple_workflow")
    p.add_argument("--technique", action="append", required=True)
    p.add_argument("--target-key", action="append", required=True,
                   help="e.g. cidr:10.0.0.0/8 or domain:lab.example.internal")
    p.add_argument("--target", default="sigma", choices=["sigma", "kql", "splunk", "yara"])
    p.add_argument("--case", default=None)
    args = p.parse_args(argv)

    s = load_settings()
    if not s.governance.redteam_scope_file:
        print("REDTEAM_SCOPE_FILE not set; this workflow requires a scope.", file=sys.stderr)
        return 2

    try:
        scope = load_scope_from_file(s.governance.redteam_scope_file)
    except ConfigError as e:
        print(f"invalid scope file: {e}", file=sys.stderr)
        return 2

    audit = AuditLog(s.governance.audit_log_path)
    audit.emit_simple(
        "scope.loaded",
        trace_id="purple",
        engagement=scope.engagement_id,
        case_id=args.case,
    )

    try:
        scope.check(target_keys=args.target_key, ttps=args.technique)
    except BlockedAction as e:
        audit.emit_simple("blocked_action", trace_id="purple", reason=str(e))
        print(json.dumps({"status": "blocked", "reason": str(e)}, indent=2))
        return 3
    except ScopeDenied as e:
        audit.emit_simple("scope.denied", trace_id="purple", reason=str(e))
        print(json.dumps({"status": "scope_denied", "reason": str(e)}, indent=2))
        return 3

    memory = ChromaMemoryClient(
        env=s.env,
        tenant=s.tenant,
        persist_dir=str(s.chroma.persist_dir) if s.chroma.persist_dir else None,
        host=s.chroma.host,
        port=s.chroma.port,
    )
    adapter = OpenClawAdapter(
        endpoint=s.openclaw.endpoint,
        api_key=s.openclaw.api_key,
        memory=memory,
        audit=audit,
        env=s.env,
        tenant=s.tenant,
    )

    detect_results = adapter.run(
        task_kind="detect",
        payload={"technique_ids": args.technique, "target_siem": args.target},
        case_id=args.case,
    )

    emulation_plan = {
        "engagement_id": scope.engagement_id,
        "scope_targets": args.target_key,
        "techniques": args.technique,
        "narrative": (
            "Emulate the listed ATT&CK techniques against in-scope assets only. "
            "Use already-deployed defensive tooling for the simulated activity. "
            "Do not generate working exploit code. Pair every step with the "
            "detection counterpart below before execution."
        ),
        "stop_conditions": [
            "any signal indicating an out-of-scope asset is touched",
            "any third-party traffic",
            "legal hold notice",
        ],
    }

    output = {
        "emulation_plan": emulation_plan,
        "paired_detections": [
            {
                "agent": r.agent,
                "status": r.status,
                "rules": r.output.get("rules") if r.status == "ok" else None,
                "trace_id": r.trace_id,
            }
            for r in detect_results
        ],
    }
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
