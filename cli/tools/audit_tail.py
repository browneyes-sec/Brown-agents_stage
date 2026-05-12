"""Tail the audit log, filtered by trace_id / event. Read-only.

Usage: python -m cli.tools.audit_tail --trace 9e3b2a1c-...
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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="audit_tail")
    p.add_argument("--path", default=None, help="Override AUDIT_LOG_PATH.")
    p.add_argument("--trace", default=None, help="Filter by trace_id.")
    p.add_argument("--event", default=None, help="Filter by event name.")
    p.add_argument("--limit", type=int, default=50)
    args = p.parse_args(argv)

    s = load_settings()
    path = Path(args.path or s.governance.audit_log_path)
    if not path.exists():
        print(f"no audit log at {path}", file=sys.stderr)
        return 1

    lines = path.read_text(encoding="utf-8").splitlines()
    out: list[dict] = []
    for line in lines:
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if args.trace and ev.get("trace_id") != args.trace:
            continue
        if args.event and ev.get("event") != args.event:
            continue
        out.append(ev)
    print(json.dumps(out[-args.limit :], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
