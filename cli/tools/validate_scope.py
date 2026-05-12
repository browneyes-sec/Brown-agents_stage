"""Validate a `RedTeamScope` YAML file. Read-only.

Usage: python -m cli.tools.validate_scope --path ./config/scope.example.yaml
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

# dev import shim
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_SRC = _REPO_ROOT / "src"
if _SRC.exists() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from brown_agents.errors import ConfigError  # noqa: E402
from brown_agents.governance.scope import (  # noqa: E402
    ALWAYS_BLOCKED_TTPS,
    load_scope_from_file,
)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="validate_scope")
    p.add_argument("--path", required=True)
    args = p.parse_args(argv)

    try:
        scope = load_scope_from_file(args.path)
    except ConfigError as e:
        print(f"INVALID: {e}", file=sys.stderr)
        return 2

    now = datetime.now(UTC)
    expired = now > scope.expires_at
    leaks = sorted(set(scope.allowed_ttps) & ALWAYS_BLOCKED_TTPS)

    out = {
        "engagement_id": scope.engagement_id,
        "authorized_by": scope.authorized_by,
        "signed_at": scope.signed_at.isoformat(),
        "expires_at": scope.expires_at.isoformat(),
        "expired": expired,
        "in_scope_count": len(scope.in_scope),
        "allowed_ttps": scope.allowed_ttps,
        "blocked_ttps": sorted(set(scope.blocked_ttps) | ALWAYS_BLOCKED_TTPS),
        "always_blocked_in_allowed": leaks,  # should always be []
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    if expired or leaks:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
