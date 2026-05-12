"""ChromaDB wrapper. Enforces collection naming, metadata schema, classification/TLP filtering.

ChromaDB is an optional runtime dependency. If unavailable, an in-memory stub backend is
used so the module is importable and unit tests run offline.
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from ..errors import MemoryWriteRejected
from .schema import (
    CANONICAL_PURPOSES,
    DEFAULT_RETENTION_DAYS,
    TLP,
    Classification,
    MemoryMetadata,
    MemoryQuery,
    MemoryRecord,
    MemoryWrite,
    classification_le,
    tlp_le,
    validate_metadata,
)

logger = logging.getLogger(__name__)

_COLLECTION_NAME_RE = re.compile(r"^(dev|staging|prod)__[a-z0-9_-]{1,32}__[a-z_]+$")


def collection_name(env: str, tenant: str, purpose: str) -> str:
    if purpose not in CANONICAL_PURPOSES:
        raise ValueError(f"unknown purpose '{purpose}'. Allowed: {CANONICAL_PURPOSES}")
    name = f"{env}__{tenant}__{purpose}"
    if not _COLLECTION_NAME_RE.match(name):
        raise ValueError(f"invalid collection name: {name}")
    return name


class _CollectionBackend(Protocol):
    def add(self, ids: list[str], documents: list[str], metadatas: list[dict[str, Any]]) -> None: ...
    def query(
        self,
        query_texts: list[str] | None,
        where: dict[str, Any] | None,
        n_results: int,
    ) -> dict[str, Any]: ...
    def delete(self, ids: list[str] | None = None, where: dict[str, Any] | None = None) -> None: ...
    def get(self, where: dict[str, Any] | None = None) -> dict[str, Any]: ...


class _InMemoryCollection:
    """Minimal in-memory backend used when chromadb is unavailable (dev/tests/offline)."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._store: dict[str, tuple[str, dict[str, Any]]] = {}

    def add(self, ids: list[str], documents: list[str], metadatas: list[dict[str, Any]]) -> None:
        for i, d, m in zip(ids, documents, metadatas):
            self._store[i] = (d, m)

    def query(
        self,
        query_texts: list[str] | None,
        where: dict[str, Any] | None,
        n_results: int,
    ) -> dict[str, Any]:
        items = [(i, d, m) for i, (d, m) in self._store.items()]
        if where:
            items = [it for it in items if _match_where(it[2], where)]
        items = items[:n_results]
        return {
            "ids": [[i for i, _, _ in items]],
            "documents": [[d for _, d, _ in items]],
            "metadatas": [[m for _, _, m in items]],
            "distances": [[0.0 for _ in items]],
        }

    def get(self, where: dict[str, Any] | None = None) -> dict[str, Any]:
        items = [(i, d, m) for i, (d, m) in self._store.items()]
        if where:
            items = [it for it in items if _match_where(it[2], where)]
        return {
            "ids": [i for i, _, _ in items],
            "documents": [d for _, d, _ in items],
            "metadatas": [m for _, _, m in items],
        }

    def delete(self, ids: list[str] | None = None, where: dict[str, Any] | None = None) -> None:
        if ids:
            for i in ids:
                self._store.pop(i, None)
        if where:
            to_del = [i for i, (_, m) in self._store.items() if _match_where(m, where)]
            for i in to_del:
                self._store.pop(i, None)


def _match_where(meta: dict[str, Any], where: dict[str, Any]) -> bool:
    for k, v in where.items():
        if isinstance(v, dict):
            for op, opv in v.items():
                mv = meta.get(k)
                if op == "$in" and mv not in opv:
                    return False
                if op == "$ne" and mv == opv:
                    return False
                if op == "$lt" and not (mv is not None and mv < opv):
                    return False
        else:
            if meta.get(k) != v:
                return False
    return True


class ChromaMemoryClient:
    """Audited wrapper over a ChromaDB client (real or stub)."""

    def __init__(
        self,
        *,
        env: str,
        tenant: str,
        persist_dir: str | None = None,
        host: str | None = None,
        port: int | None = None,
    ) -> None:
        self.env = env
        self.tenant = tenant
        self._collections: dict[str, _CollectionBackend] = {}
        self._client = self._build_client(persist_dir=persist_dir, host=host, port=port)

    def _build_client(
        self, *, persist_dir: str | None, host: str | None, port: int | None
    ) -> Any:
        try:
            import chromadb  # type: ignore
        except ImportError:
            logger.warning("chromadb not installed; using in-memory stub backend")
            return None

        if host and port:
            return chromadb.HttpClient(host=host, port=port)
        if persist_dir:
            return chromadb.PersistentClient(path=persist_dir)
        return chromadb.EphemeralClient()

    def collection(self, purpose: str) -> _CollectionBackend:
        name = collection_name(self.env, self.tenant, purpose)
        if name in self._collections:
            return self._collections[name]
        if self._client is None:
            backend: _CollectionBackend = _InMemoryCollection(name)
        else:
            backend = self._client.get_or_create_collection(name=name)
        self._collections[name] = backend
        return backend

    def write(self, write: MemoryWrite) -> str:
        validate_metadata(write.metadata)
        if not write.text:
            raise MemoryWriteRejected("empty text")
        if not _looks_safe(write.text):
            raise MemoryWriteRejected("content appears to contain credentials/secrets")
        purpose = write.collection
        # Apply default retention if not set
        if write.metadata.retention_days is None and purpose in DEFAULT_RETENTION_DAYS:
            write.metadata.retention_days = DEFAULT_RETENTION_DAYS[purpose]
        backend = self.collection(purpose)
        rec_id = write.id or str(uuid.uuid4())
        backend.add(
            ids=[rec_id],
            documents=[write.text],
            metadatas=[write.metadata.to_chroma()],
        )
        if write.metadata.tlp == "red":
            logger.warning("tlp_red_write collection=%s id=%s", purpose, rec_id)
        return rec_id

    def query(self, q: MemoryQuery) -> list[MemoryRecord]:
        backend = self.collection(q.collection)
        result = backend.query(
            query_texts=[q.query_text] if q.query_text else None,
            where=q.where,
            n_results=q.k,
        )
        records: list[MemoryRecord] = []
        ids = (result.get("ids") or [[]])[0]
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[None] * len(ids)])[0]
        for rid, text, meta, dist in zip(ids, docs, metas, distances):
            md = _metadata_from_chroma(meta)
            # enforce clearance filtering
            if not classification_le(md.classification, q.max_classification):
                continue
            if not tlp_le(md.tlp, q.max_tlp):
                continue
            records.append(MemoryRecord(id=rid, text=text, metadata=md, score=dist))
        return records

    def sweep(self, now: datetime | None = None) -> int:
        """Delete records past retention. Returns count deleted."""
        now = now or datetime.now(UTC)
        deleted = 0
        for purpose in CANONICAL_PURPOSES:
            try:
                backend = self.collection(purpose)
            except ValueError:
                continue
            got = backend.get(where=None)
            ids = got.get("ids") or []
            metas = got.get("metadatas") or []
            stale_ids: list[str] = []
            for rid, meta in zip(ids, metas):
                retention = meta.get("retention_days", -1)
                if retention is None or retention < 0:
                    retention = DEFAULT_RETENTION_DAYS.get(purpose, 365)
                created_at_s = meta.get("created_at")
                if not created_at_s:
                    continue
                try:
                    created = datetime.fromisoformat(created_at_s)
                except ValueError:
                    continue
                if created + timedelta(days=int(retention)) < now:
                    stale_ids.append(rid)
            if stale_ids:
                backend.delete(ids=stale_ids)
                deleted += len(stale_ids)
        return deleted


_SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),  # AWS access key id
    re.compile(r"AIza[0-9A-Za-z_\-]{35}"),  # GCP API key
    re.compile(r"xox[abprs]-[0-9A-Za-z-]{10,}"),  # Slack token
    re.compile(r"sk-[A-Za-z0-9]{20,}"),  # generic provider key
]


def _looks_safe(text: str) -> bool:
    return all(not pat.search(text) for pat in _SECRET_PATTERNS)


def _metadata_from_chroma(meta: dict[str, Any]) -> MemoryMetadata:
    created_raw = meta.get("created_at") or datetime.now(UTC).isoformat()
    try:
        created = datetime.fromisoformat(created_raw)
    except ValueError:
        created = datetime.now(UTC)
    tags_raw = meta.get("tags") or ""
    tags = [t for t in tags_raw.split(",") if t] if isinstance(tags_raw, str) else list(tags_raw)
    retention = meta.get("retention_days")
    return MemoryMetadata(
        source=meta.get("source", "unknown"),
        classification=_safe_classification(meta.get("classification", "internal")),
        tlp=_safe_tlp(meta.get("tlp", "amber")),
        created_at=created,
        case_id=meta.get("case_id") or None,
        agent=meta.get("agent") or None,
        retention_days=None if retention in (None, -1) else int(retention),
        tags=tags,
        schema_version=int(meta.get("schema_version", 1)),
    )


def _safe_classification(v: Any) -> Classification:
    return v if v in ("public", "internal", "restricted") else "internal"


def _safe_tlp(v: Any) -> TLP:
    return v if v in ("white", "green", "amber", "red") else "amber"
