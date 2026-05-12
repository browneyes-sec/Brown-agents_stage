from __future__ import annotations

from datetime import UTC, datetime

import pytest

from brown_agents.errors import MemoryWriteRejected
from brown_agents.memory.chroma_client import ChromaMemoryClient, collection_name
from brown_agents.memory.schema import (
    MemoryMetadata,
    MemoryQuery,
    MemoryWrite,
    classification_le,
    tlp_le,
    validate_metadata,
)


def _meta(**kw):
    base = {
        "source": "agent:test",
        "classification": "internal",
        "tlp": "amber",
        "created_at": datetime.now(UTC),
    }
    base.update(kw)
    return MemoryMetadata(**base)


def test_collection_naming():
    assert collection_name("dev", "acme", "threat_intel") == "dev__acme__threat_intel"
    with pytest.raises(ValueError):
        collection_name("dev", "acme", "not_a_purpose")
    with pytest.raises(ValueError):
        collection_name("BAD", "acme", "threat_intel")


def test_metadata_validation_rules():
    validate_metadata(_meta())
    with pytest.raises(ValueError):
        validate_metadata(_meta(classification="x"))
    with pytest.raises(ValueError):
        validate_metadata(_meta(tlp="purple"))
    with pytest.raises(ValueError):
        # tlp=red requires classification=restricted
        validate_metadata(_meta(tlp="red", classification="internal"))


def test_write_rejects_secrets():
    c = ChromaMemoryClient(env="dev", tenant="t")
    w = MemoryWrite(
        collection="threat_intel",
        id="1",
        text="leaked key: AKIAABCDEFGHIJKLMNOP",
        metadata=_meta(),
    )
    with pytest.raises(MemoryWriteRejected):
        c.write(w)


def test_write_and_query_roundtrip():
    c = ChromaMemoryClient(env="dev", tenant="t")
    c.write(
        MemoryWrite(
            collection="threat_intel",
            id="r1",
            text="IOC: 198.51.100.5 - APT-x C2",
            metadata=_meta(tags=["T1071", "ioc"]),
        )
    )
    rs = c.query(MemoryQuery(collection="threat_intel", query_text="APT-x", k=5))
    assert len(rs) == 1
    assert rs[0].id == "r1"


def test_query_filters_by_classification():
    c = ChromaMemoryClient(env="dev", tenant="t")
    c.write(
        MemoryWrite(
            collection="case_history",
            id="ok",
            text="public note",
            metadata=_meta(classification="public", tlp="white"),
        )
    )
    c.write(
        MemoryWrite(
            collection="case_history",
            id="hidden",
            text="restricted detail",
            metadata=_meta(classification="restricted", tlp="red"),
        )
    )
    rs = c.query(
        MemoryQuery(
            collection="case_history",
            query_text="note",
            k=10,
            max_classification="internal",
            max_tlp="amber",
        )
    )
    ids = {r.id for r in rs}
    assert "ok" in ids
    assert "hidden" not in ids


def test_ordering_helpers():
    assert classification_le("public", "restricted")
    assert not classification_le("restricted", "public")
    assert tlp_le("white", "red")
    assert not tlp_le("red", "amber")
