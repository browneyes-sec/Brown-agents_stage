"""Minimal MCP-style stdio server stub.

Line-delimited JSON over stdin/stdout. Methods handled:

  * `initialize`             -> manifest header
  * `manifest`               -> full manifest dict
  * `tools/list`             -> list of tool descriptors
  * `tools/plan`             -> ToolPlan for one tool (dry-run)
  * `agents/list`            -> list of agent manifests
  * `dtp/schema`             -> DTP schema header (version + kinds)
  * `shutdown`               -> ack and exit

This stub is intentionally read-only / plan-only. It will never invoke an
active tool live, even if asked, because that requires a RedTeamScope token
and a second-approver flow that lives in the CLI/library, not in an MCP
client. Use `brage run ...` for that.
"""
from __future__ import annotations

import json
import logging
import sys
from collections.abc import Callable
from typing import Any, TextIO

from ..dtp.packet import build_task_packet
from ..tools.base import ToolPlan
from ..tools.registry import ToolRegistry, default_registry
from .manifest import build_manifest

logger = logging.getLogger(__name__)


def _ok(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _err(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def dispatch(
    message: dict[str, Any],
    *,
    registry: ToolRegistry | None = None,
) -> dict[str, Any]:
    """Pure-function dispatcher. Easy to unit-test."""
    reg = registry or default_registry()
    method = message.get("method")
    req_id = message.get("id")
    params = message.get("params") or {}

    if method in (None, ""):
        return _err(req_id, -32600, "missing method")

    handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
        "initialize": lambda p: _initialize(),
        "manifest": lambda p: build_manifest(registry=reg),
        "tools/list": lambda p: [t.describe() for t in sorted(reg, key=lambda x: x.name)],
        "tools/plan": lambda p: _plan_tool(reg, p),
        "agents/list": lambda p: _agents_list(),
        "dtp/schema": lambda p: _dtp_schema(),
        "shutdown": lambda p: {"shutdown": True},
    }

    handler = handlers.get(method)
    if handler is None:
        return _err(req_id, -32601, f"method not found: {method}")
    try:
        result = handler(params)
    except Exception as e:  # noqa: BLE001
        return _err(req_id, -32000, f"{type(e).__name__}: {e}")
    return _ok(req_id, result)


def _initialize() -> dict[str, Any]:
    m = build_manifest()
    return {
        "protocol": m["protocol"],
        "protocol_version": m["protocol_version"],
        "server": m["server"],
        "dtp": m["dtp"],
    }


def _agents_list() -> list[dict[str, Any]]:
    m = build_manifest()
    return m["agents"]


def _dtp_schema() -> dict[str, Any]:
    m = build_manifest()
    return m["dtp"]


def _plan_tool(reg: ToolRegistry, params: dict[str, Any]) -> dict[str, Any]:
    name = params.get("name")
    if not name:
        raise ValueError("missing 'name'")
    tool = reg.get(name)
    if tool is None:
        raise ValueError(f"unknown tool: {name}")

    # Build a dry-run DTP packet so safety state is explicit.
    packet = build_task_packet(
        kind="tool.invoke",
        title=f"Plan tool {name}",
        description=params.get("description", f"MCP plan for {name}"),
        requested_by=params.get("requested_by", "mcp-client"),
        payload=dict(params.get("input") or {}),
    )
    plan: ToolPlan = tool.plan(packet.payload, packet)
    return {
        "name": tool.name,
        "safety_class": tool.safety_class,
        "requires_scope": tool.requires_scope,
        "plan": {
            "commands": list(plan.commands),
            "rationale": plan.rationale,
            "references": list(plan.references),
            "safety_notes": list(plan.safety_notes),
        },
    }


class McpStdioServer:
    """Tiny JSON-RPC-over-stdio loop.

    Lines are JSON objects; one per line in each direction. Designed for
    Linux/Unix/containerized environments (no platform-specific syscalls).
    """

    def __init__(
        self,
        *,
        registry: ToolRegistry | None = None,
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
    ) -> None:
        self.registry = registry or default_registry()
        self.stdin = stdin or sys.stdin
        self.stdout = stdout or sys.stdout

    def serve_one(self, line: str) -> str | None:
        line = line.strip()
        if not line:
            return None
        try:
            message = json.loads(line)
        except json.JSONDecodeError as e:
            return json.dumps(_err(None, -32700, f"parse error: {e}"), sort_keys=True)
        response = dispatch(message, registry=self.registry)
        return json.dumps(response, sort_keys=True)

    def serve_forever(self) -> int:
        while True:
            line = self.stdin.readline()
            if not line:
                return 0
            out = self.serve_one(line)
            if out is None:
                continue
            self.stdout.write(out + "\n")
            self.stdout.flush()
            try:
                payload = json.loads(out)
                if (payload.get("result") or {}).get("shutdown"):
                    return 0
            except json.JSONDecodeError:
                continue
