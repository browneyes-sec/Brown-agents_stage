"""Tests for the MCP manifest and stdio dispatcher."""
from __future__ import annotations

import json

from brown_agents.mcp import build_manifest, dispatch
from brown_agents.mcp.server import McpStdioServer


def test_manifest_has_protocol_and_tools():
    m = build_manifest()
    assert m["protocol"] == "mcp"
    assert m["protocol_version"].startswith("0.1.0")
    assert isinstance(m["tools"], list)
    assert len(m["tools"]) > 0
    assert isinstance(m["agents"], list)
    assert m["dtp"]["schema_version"] >= 1
    # Always-blocked TTPs surfaced
    assert "T1486" in m["safety"]["always_blocked_ttps"]


def test_manifest_lists_three_operations():
    m = build_manifest()
    assert set(m["operations"]) == {"osint", "validation", "triage"}


def test_dispatch_initialize():
    resp = dispatch({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert resp["id"] == 1
    assert "result" in resp
    assert resp["result"]["protocol"] == "mcp"


def test_dispatch_tools_list_includes_known_tool():
    resp = dispatch({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {t["name"] for t in resp["result"]}
    assert "whois_lookup" in names
    assert "nmap_planner" in names


def test_dispatch_tools_plan_returns_plan():
    resp = dispatch(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/plan",
            "params": {"name": "whois_lookup", "input": {"target": "example.internal"}},
        }
    )
    assert "result" in resp, resp
    assert resp["result"]["name"] == "whois_lookup"
    assert resp["result"]["safety_class"] == "passive"
    assert any("example.internal" in c for c in resp["result"]["plan"]["commands"])


def test_dispatch_unknown_method_returns_error():
    resp = dispatch({"jsonrpc": "2.0", "id": 4, "method": "nope"})
    assert "error" in resp
    assert resp["error"]["code"] == -32601


def test_dispatch_missing_method_returns_error():
    resp = dispatch({"jsonrpc": "2.0", "id": 5})
    assert "error" in resp


def test_stdio_serve_one_handles_parse_error():
    s = McpStdioServer()
    out = s.serve_one("{not json")
    payload = json.loads(out)
    assert "error" in payload
    assert payload["error"]["code"] == -32700


def test_stdio_serve_one_returns_response_for_valid_input():
    s = McpStdioServer()
    out = s.serve_one(json.dumps({"jsonrpc": "2.0", "id": "x", "method": "manifest"}))
    payload = json.loads(out)
    assert "result" in payload
    assert payload["result"]["protocol"] == "mcp"
