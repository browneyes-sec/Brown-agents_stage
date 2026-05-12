# Configuring Secrets

This project **must never** contain real credentials. Secrets live in the environment or a secret manager and are read at runtime via `brown_agents.config.load_settings()`.

> *Versión corta en español al final.*

## The three approved ways

### A. Local development — `.env` file (untracked)

1. `cp .env.example .env`
2. Edit `.env` with placeholders or your own keys. Example:
   ```dotenv
   OPENROUTER_API_KEY=<your-openrouter-key>          # e.g. sk-or-v1-...
   OPENCLAW_API_KEY=<your-openclaw-key>
   CHROMA_PERSIST_DIR=./.chroma
   AUDIT_LOG_PATH=./audit.log
   REDTEAM_SCOPE_FILE=./config/scope.example.yaml
   ```
3. Load it (e.g. `set -a; source .env; set +a` or use `direnv`).
4. **Verify**: `git check-ignore -v .env` should print the `.gitignore` rule that excludes it.

The repo's `.gitignore` already excludes `.env`, `.env.*` (with an exception for `.env.example`), `audit.log`, and `.chroma/`. **Do not** delete or weaken these rules.

### B. CI / GitHub Actions — GitHub Secrets

In GitHub: **Settings → Secrets and variables → Actions → New repository secret**. Reference them from a workflow as environment variables, e.g.:

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    env:
      OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
      OPENCLAW_API_KEY:   ${{ secrets.OPENCLAW_API_KEY }}
    steps:
      - uses: actions/checkout@v4
      - run: python -m pytest -q
```

- Mark live-LLM tests with a `@pytest.mark.live` marker and skip them by default. Run them only in a job that has `OPENROUTER_API_KEY` injected.
- Never `echo $OPENROUTER_API_KEY` in logs or scripts.
- Use the **environment-level** secret with required reviewers for any job that could exfiltrate.

### C. Production — secret manager

In any non-trivial deployment, fetch secrets at process start from a manager (AWS Secrets Manager, GCP Secret Manager, HashiCorp Vault, K8s Secrets with EncryptionConfiguration). Export them into the process environment via the runtime — never as files on disk in tracked locations.

## What goes where (cheat sheet)

| Variable | Local | CI | Prod | Notes |
|---|---|---|---|---|
| `OPENROUTER_API_KEY` | `.env` | GitHub secret | secret manager | required for live LLM calls |
| `OPENCLAW_API_KEY`   | `.env` | GitHub secret | secret manager | required for OpenClaw orchestration |
| `CHROMA_PERSIST_DIR` | `.env` | n/a (tmp dir)  | n/a (use host)  | filesystem path |
| `CHROMA_HOST/PORT`   | optional | optional | use these | hosted Chroma |
| `REDTEAM_SCOPE_FILE` | `.env` | secret-mounted file | secret manager | not a secret per se, but contains engagement detail |
| `AUDIT_LOG_PATH`     | `.env` | log volume | log volume | append-only |

## Hard rules

1. **Never commit a populated `.env`.** If you do by accident, rotate the key immediately and run `git filter-repo` / GitHub's secret-scanning push-protection.
2. **Never paste a key into a chat, issue, PR description, or screenshot.** Use the word `<your-openrouter-key>` instead. If someone (anyone) pastes a real key to you, treat it as compromised and tell them to rotate.
3. **Never log a secret.** The framework's loggers and audit log are designed not to — keep it that way.
4. **Never embed a key in a prompt.** The `ProviderRouter` reads it from config; agents do not need it.
5. **Never bake a key into a container image or a Docker label.**
6. **Never bypass the credential-pattern check in `ChromaMemoryClient.write()`.** If it fires, that means something in your text looks like a credential. Inspect, redact, retry.

## If a key leaks

1. **Rotate it** in the provider's dashboard immediately.
2. Search the repo: `git log -p -S '<prefix-of-key>'`.
3. If found, treat the commit as compromised. Force-rotate, force-push only with explicit owner approval, and run secret-scanning.
4. File an audit-log entry under `event: "secret.leaked"` with the impacted scope.
5. Update `docs/audits/` with the incident timeline.

---

## Versión corta en español

- Los secretos viven en `.env` (local), GitHub Secrets (CI) o un secret manager (producción). **Nunca** en el código ni en mensajes.
- `.gitignore` ya excluye `.env`, `.env.*`, `audit.log`, `.chroma/`. No quitar esas reglas.
- Si una clave se filtra: **rotar inmediatamente**, buscar en el historial, y registrar el incidente en `docs/audits/`.
