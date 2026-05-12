"""Brown-agents_stage CLI surface.

The CLI is intentionally thin: it parses arguments and dispatches into the
package (`brown_agents.*`). Safety gates and audit live in the package, so the
CLI cannot bypass them.

Subpackages:
- `cli.tools` — small read-only utilities (validate scope, dump manifests, etc.)
- `cli.pro`   — advanced operations (multi-step runs, scope-gated workflows).
"""
from __future__ import annotations

__all__ = ["bagents"]
