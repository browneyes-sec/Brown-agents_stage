# Memory Model — ChromaDB

ChromaDB is the **only** persistent vector store. All reads/writes go through `brown_agents.memory.chroma_client.ChromaMemoryClient`.

## Collection naming

```
<env>__<tenant>__<purpose>
```

- `env`: `dev` | `staging` | `prod`
- `tenant`: short slug, lowercase, `[a-z0-9_-]`
- `purpose`: see canonical list below

Examples:
- `prod__acme__threat_intel`
- `dev__sandbox__hunt_findings`

## Canonical purposes

| Purpose | Contents | Default retention |
|---|---|---|
| `threat_intel` | IOC enrichment, CVE notes, ATT&CK references | 365d |
| `prior_hunts` | Hunt hypotheses + queries + outcomes | 365d |
| `hunt_findings` | Findings from completed hunts | 730d |
| `detection_library` | Rules (Sigma/KQL/SPL/YARA) + tuning notes | 1825d |
| `case_history` | Incident timelines, triage notes | 1095d |
| `reports` | Generated reports (analyst-facing) | 1095d |
| `engagement_scope` | Red-team scope tokens & rules of engagement | 90d post-engagement |
| `engagement_plans` | Adversary emulation plans (TTPs) | 365d |
| `audit` | Structured audit events (write-only-ish) | 1825d |

## Metadata schema (every record)

```python
class MemoryMetadata(BaseModel):
    source: str                                    # e.g. "analyst:jdoe", "agent:threat_hunter"
    classification: Literal["public", "internal", "restricted"]
    tlp: Literal["white", "green", "amber", "red"]
    created_at: datetime                           # UTC
    case_id: str | None
    agent: str | None                              # the agent that wrote it
    retention_days: int                            # overrides collection default if set
    tags: list[str] = []                           # ATT&CK technique IDs, CVE IDs, etc.
    schema_version: int = 1
```

## Rules

- **Never** persist:
  - real credentials, API tokens, private keys
  - unredacted PII unless `classification=restricted` AND a documented business case is in `tags`
  - working exploit code or weaponized payloads
- **Read filtering**: queries must filter on the caller's max classification + TLP. Records above clearance are excluded server-side by the wrapper.
- **Writes** always include the full metadata; missing fields → write rejected.
- **Embeddings**: default model selected via `BROWN_AGENTS_EMBEDDING_MODEL` env var. Use a small, license-clean embedding model for offline dev (e.g. `all-MiniLM-L6-v2` via sentence-transformers, optional dependency).
- **Retention sweep**: `ChromaMemoryClient.sweep(now=...)` runs on a schedule (out-of-band) and deletes records past `created_at + retention_days`.
- **TLP:red**: requires explicit per-write attestation; the wrapper logs `tlp_red_write` audit events.

## Why ChromaDB

- Local-first dev (`PersistentClient(path=...)`), trivial to switch to hosted (`HttpClient(host, port)`).
- Per-collection metadata filtering — cheap to enforce classification/TLP at the wrapper layer.
- License-clean and pure-Python deps.
