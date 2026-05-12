# Security & Safety Audit Checklist

Walk this list during PR review for sensitive changes, and end-to-end on a quarterly cadence.

## 1. Defensive posture

- [ ] No new offensive automation, evasion engineering, credential-theft pipeline, persistence implant, mass scanner, or destructive payload was added.
- [ ] No always-blocked TTP (T1486, T1485, T1561, T1565, T1491, T1490) is referenced as something the system will *produce* (referencing it for detection is fine).
- [ ] No working exploit code targeting third-party software is introduced.
- [ ] No bypass / "skip safety" flag was added to any code path or CLI.

## 2. Authorization gate (`RedTeamScope`)

- [ ] Every agent with `safety_profile: redteam-scoped` calls `RedTeamScope.check(...)` before any tool/LLM call.
- [ ] `ALWAYS_BLOCKED_TTPS` is consulted unconditionally — not gated on scope contents.
- [ ] The scope-expiry path is enforced (an expired scope raises `ScopeDenied`).
- [ ] New TTPs added to `allowed_ttps` in the example scope are appropriate for defensive emulation, not pure offense.

## 3. Memory (ChromaDB)

- [ ] All new memory writes pass through `ChromaMemoryClient.write()`.
- [ ] Collection name uses the canonical `<env>__<tenant>__<purpose>` form.
- [ ] Metadata includes `source`, `classification`, `tlp`, `created_at`; `retention_days` defaults from the purpose table if not set.
- [ ] No path writes raw credentials, private keys, or unredacted PII. The pattern-based safety check is still active.
- [ ] Reads filter on `max_classification` and `max_tlp` consistent with the caller's clearance.
- [ ] `tlp:red` is only written with `classification:restricted` and is followed by an audit event.

## 4. LLM providers

- [ ] `OPENROUTER_API_KEY` (and any other secret) is read from environment only — never hard-coded, never committed, never logged.
- [ ] `ProviderRouter` raises `ProviderUnavailable` on exhaustion (not a stub).
- [ ] Capability filter is honored (no tool-use call to a non-tool model).
- [ ] Trace IDs are attached and audit events emitted.
- [ ] TLS is enforced; plaintext HTTP is rejected except for `localhost`.

## 5. Audit log

- [ ] Every agent run emits at minimum `packet.built` and (`agent.ok` | `agent.refused`).
- [ ] `RedTeamScope` denials emit `scope.denied` with reason.
- [ ] Always-blocked actions emit `blocked_action` with the action class — never with the requested payload verbatim.
- [ ] Log lines do not contain plaintext credentials, session tokens, unredacted PII, or `tlp:red` content.
- [ ] `AUDIT_LOG_PATH` exists and is writable.

## 6. Code health

- [ ] `ruff check src tests` passes.
- [ ] `python -m pytest` passes offline (no network, no API keys).
- [ ] `python -m compileall -q src tests` passes.
- [ ] New types have hints; new public functions have docstrings only where the *why* is non-obvious.
- [ ] No new optional-dep imports happen at module top-level (lazy-import inside functions).

## 7. Repo hygiene

- [ ] `.gitignore` still excludes `.env`, `.env.*`, `audit.log`, `.chroma/`.
- [ ] No real secret appears anywhere (`grep` for `sk-`, `AKIA`, `BEGIN PRIVATE KEY`, `xox[abprs]-`, `AIza`). Test-only synthetic strings clearly marked as test data are acceptable.
- [ ] New docs link from `architecture.md` or `docs/context-engineering/` so they're discoverable.

## 8. If this PR relaxes a guardrail

- [ ] An ADR records the decision, with an explicit *Safety / security impact* section.
- [ ] A second reviewer has signed off in the PR body.
- [ ] The reverse migration path is documented (how to put the guardrail back).
