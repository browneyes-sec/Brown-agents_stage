"""Print the loaded agent manifests as JSON. Read-only.

Usage: python -m cli.tools.dump_manifests
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_SRC = _REPO_ROOT / "src"
if _SRC.exists() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from brown_agents.agents.manifest import load_all_manifests  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    manifests_dir = _SRC / "brown_agents" / "manifests"
    manifests = load_all_manifests(manifests_dir)
    print(json.dumps({n: asdict(m) for n, m in manifests.items()}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
