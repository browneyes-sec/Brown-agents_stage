from __future__ import annotations

from brown_agents.config import load_settings


def test_defaults_when_env_empty(monkeypatch):
    for k in [
        "BROWN_AGENTS_ENV",
        "BROWN_AGENTS_TENANT",
        "OPENROUTER_API_KEY",
        "OPENCLAW_ENDPOINT",
        "CHROMA_PERSIST_DIR",
        "CHROMA_HOST",
        "REDTEAM_SCOPE_FILE",
    ]:
        monkeypatch.delenv(k, raising=False)
    s = load_settings()
    assert s.env == "dev"
    assert s.tenant == "default"
    assert s.openrouter.available is False
    assert s.openclaw.available is False
    assert s.chroma.mode == "memory"


def test_openrouter_populated(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-1234567890abcdef")
    monkeypatch.setenv("OPENROUTER_FALLBACK_MODELS", "a/b,c/d , e/f")
    s = load_settings()
    assert s.openrouter.available
    assert s.openrouter.fallback_models == ["a/b", "c/d", "e/f"]


def test_chroma_modes(monkeypatch, tmp_path):
    monkeypatch.delenv("CHROMA_HOST", raising=False)
    monkeypatch.delenv("CHROMA_PORT", raising=False)
    monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
    assert load_settings().chroma.mode == "persistent"

    monkeypatch.setenv("CHROMA_HOST", "localhost")
    monkeypatch.setenv("CHROMA_PORT", "8000")
    assert load_settings().chroma.mode == "http"
