"""memory_retriever: single audited entry point to ChromaDB."""
from __future__ import annotations

from ..memory.schema import MemoryQuery, MemoryWrite
from .base import AgentResult, BaseAgent, ContextPacket


class MemoryRetriever(BaseAgent):
    name = "memory_retriever"
    role = "Audited read/write entry point to ChromaDB."
    safety_profile = "defensive"
    allowed_tools: list[str] = []
    memory_collections = ["*"]  # all, but classification/TLP filtered

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        op = payload.get("op")
        if op == "query":
            q = MemoryQuery(
                collection=payload["collection"],
                query_text=payload.get("query_text"),
                where=payload.get("where"),
                k=int(payload.get("k", 5)),
                max_classification=payload.get("max_classification", packet.classification),
                max_tlp=payload.get("max_tlp", packet.tlp),
            )
            records = self.memory.query(q)
            return self.ok(
                packet,
                {
                    "records": [
                        {
                            "id": r.id,
                            "text": r.text,
                            "classification": r.metadata.classification,
                            "tlp": r.metadata.tlp,
                            "source": r.metadata.source,
                            "tags": r.metadata.tags,
                        }
                        for r in records
                    ]
                },
            )
        if op == "write":
            w = MemoryWrite(
                collection=payload["collection"],
                id=payload.get("id", ""),
                text=payload["text"],
                metadata=payload["metadata"],
            )
            rid = self.memory.write(w)
            return self.ok(packet, {"id": rid})
        return self.refuse(packet, f"unknown memory op '{op}'")
