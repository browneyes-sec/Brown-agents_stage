# MCP Readiness

This repo ships an **MCP (Model Context Protocol) readiness layer** under
`brown_agents.mcp`. It exposes the framework's agents, composable tools,
and DTP schema in a shape compatible with MCP tool-discovery semantics —
without depending on the MCP SDK or any networking client.

> **Scope of this scaffold.** Production deployments should swap the bundled
> stdio stub for the official MCP SDK once a target client is chosen. The
> stub here is dependency-light so it imports and tests offline on Linux,
> Unix, and inside containers.

## What is exposed

```bash
brage mcp manifest
```

Returns a JSON manifest with:

- `protocol` / `protocol_version` (`mcp` / `0.1.0-brage`),
- `server` block (name, version, transports),
- `dtp` block (schema version, always-dry-run kinds),
- `tools` (list of tool descriptors + per-tool input schema),
- `agents` (loaded manifest summaries),
- `operations` (`osint`, `validation`, `triage`),
- `safety` block (always-blocked TTPs, redteam-scoped requirements).

## Stdio server

```bash
brage mcp serve --stdio
```

A minimal line-delimited JSON-RPC server. One request per line on stdin;
one response per line on stdout. Methods implemented:

| Method | Purpose |
|---|---|
| `initialize` | manifest header |
| `manifest` | full manifest |
| `tools/list` | tool descriptors |
| `tools/plan` | plan a single tool against `params.input` |
| `agents/list` | agent manifests |
| `dtp/schema` | DTP schema header |
| `shutdown` | acknowledge and exit |

`tools/plan` is **always dry-run**: it returns commands, rationale, and
references but never executes anything. Active tools still report their
`safety_class` and `requires_scope` so an MCP host can decide whether to
escalate to the (out-of-band) approval flow.

## Linux / Unix / container readiness

The server has no platform-specific syscalls, no signal handling, no
external libraries. Wrap it in a container with:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml /app/
COPY src /app/src
COPY cli /app/cli
RUN pip install -e .
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "cli.brage", "mcp", "serve", "--stdio"]
```

Recommended hardening for containerized MCP servers:

- Run as a non-root user.
- Read-only root filesystem; mount `AUDIT_LOG_PATH` and `CHROMA_PERSIST_DIR`
  as the only writable volumes.
- No outbound network unless a passive OSINT tool genuinely needs it (and
  even then, prefer reverse-proxy egress with allowlists).
- Pin the manifest schema version on the client side; refuse on mismatch.

## Compatibility

The manifest format intentionally lines up with the *shape* of MCP tool
discovery so a client that already speaks MCP can introspect this server
with little glue. The protocol version is suffixed `-brage` so it is
unambiguous which dialect a client is talking to.

## Roadmap

- Adopt the official `mcp` Python SDK once a target client is selected.
- Add `resources/list` for evidence artifacts.
- Add `prompts/list` once the prompt-template path on agent manifests is
  populated.
