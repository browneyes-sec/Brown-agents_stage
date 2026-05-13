"""MCP (Model Context Protocol) readiness layer.

This module exposes:

  * a *manifest* describing the agents, tools, and DTP schema in an
    MCP-compatible JSON shape (so an MCP host can introspect Brown-agents);
  * a *stdio server stub* that speaks a minimal subset of the protocol over
    line-delimited JSON. It is dependency-light by design — production
    deployments should swap it for the official MCP SDK once a target client
    is chosen.

Why dependency-light: this repo's CI runs offline; we want the manifest and
stub to be importable and testable without `mcp`, `pydantic`, or any
networking client. The stub speaks enough to satisfy `tools/list`,
`tools/describe`, and `tools/plan` for Linux/Unix/containerized environments.
"""
from __future__ import annotations

from .manifest import (
    MCP_PROTOCOL_VERSION,
    build_manifest,
    manifest_to_json,
)
from .server import McpStdioServer, dispatch

__all__ = [
    "MCP_PROTOCOL_VERSION",
    "McpStdioServer",
    "build_manifest",
    "dispatch",
    "manifest_to_json",
]
