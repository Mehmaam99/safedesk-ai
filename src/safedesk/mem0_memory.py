"""FR-06: Mem0 long-term memory provider — fully local ($0, no card).

MEM0_ENABLED=true switches tools/auto-writer/recall (memory.py) to this
vector-backed provider:

- llm: mem0 native Groq provider (GROQ_API_KEY, free tier) — only contacted
  when a memory is added with infer=True; explicit `remember_preference`
  tool writes use infer=False (no LLM call, no cost)
- embedder: fastembed ONNX `sentence-transformers/all-MiniLM-L6-v2`
  (runs locally, downloaded once into the fastembed cache)
- vector store: local Qdrant at MEM0_QDRANT_PATH (default data/qdrant)
- history: local SQLite at MEM0_HISTORY_DB_PATH (default data/mem0_history.db)

mem0 telemetry (posthog) is disabled before import for privacy. Everything
stays on this machine; nothing here can bill you.
"""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

from safedesk.config import Settings, settings
from safedesk.memory import MemoryProvider, redact_fact

log = logging.getLogger(__name__)

_lock = threading.Lock()
_client = None  # cached singleton mem0 Memory client

# fastembed model -> embedding dims (Qdrant collection needs the right number)
KNOWN_EMBED_DIMS = {
    "sentence-transformers/all-MiniLM-L6-v2": 384,
    "sentence-transformers/all-MiniLM-L12-v2": 384,
    "BAAI/bge-small-en-v1.5": 384,
    "thenlper/gte-large": 1024,
}


def embed_dims_for(model: str, cfg: Settings | None = None) -> int:
    cfg = cfg or settings
    return KNOWN_EMBED_DIMS.get(model, cfg.mem0_embed_dims)


def build_mem0_config(cfg: Settings | None = None) -> dict:
    """Pure config builder — unit-testable offline (no mem0 import, no network)."""
    cfg = cfg or settings
    return {
        "llm": {
            "provider": "groq",
            "config": {
                "model": cfg.mem0_llm_model,
                "api_key": cfg.groq_api_key,
                "temperature": 0.0,
            },
        },
        "embedder": {
            "provider": "fastembed",
            "config": {"model": cfg.mem0_embed_model},
        },
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "collection_name": cfg.mem0_collection,
                "path": cfg.mem0_qdrant_path,
                "on_disk": True,
                "embedding_model_dims": embed_dims_for(cfg.mem0_embed_model, cfg),
            },
        },
        "history_db_path": cfg.mem0_history_db_path,
    }


def mem0_import_available() -> bool:
    try:
        import mem0  # noqa: F401

        return True
    except ImportError:
        return False


def get_mem0_client():
    """Cached singleton `Memory` client (built once per process)."""
    global _client
    with _lock:
        if _client is None:
            os.environ.setdefault("MEM0_TELEMETRY", "False")  # no posthog calls
            from mem0 import Memory

            Path(settings.mem0_qdrant_path).mkdir(parents=True, exist_ok=True)
            Path(settings.mem0_history_db_path).parent.mkdir(parents=True, exist_ok=True)
            _client = Memory.from_config(build_mem0_config())
    return _client


class Mem0Provider(MemoryProvider):
    """Vector-backed long-term memory scoped by staff `user_id`.

    Mem0 stores per-user rows; `search` is real semantic (vector) search.
    All writes go through `redact_fact` so card-like numbers never land in
    Qdrant. RBAC masking of PII fields is enforced at the tool boundary in
    FR-07.
    """

    def __init__(self, client) -> None:
        self.client = client

    # -- internal ---------------------------------------------------------
    def _rows(self, user_id: str) -> list[dict]:
        res = self.client.get_all(filters={"user_id": user_id}, top_k=100)
        return list((res or {}).get("results") or [])

    # -- MemoryProvider ----------------------------------------------------
    def add(self, user_id: str, fact: str, source: str = "tool") -> bool:
        fact = redact_fact(fact)
        if not fact:
            return False
        known = {f.lower() for f in self.list(user_id)}
        if fact.lower() in known:
            return False
        try:
            # infer=False: store the explicit fact as-is — no LLM call, $0
            self.client.add(fact, user_id=user_id, infer=False,
                            metadata={"source": source})
        except Exception:  # noqa: BLE001
            log.debug("mem0 add failed", exc_info=True)
            return False
        return True

    def list(self, user_id: str) -> list[str]:
        try:
            return [str(r.get("memory", "")) for r in self._rows(user_id)]
        except Exception:  # noqa: BLE001
            log.debug("mem0 get_all failed", exc_info=True)
            return []

    def search(self, user_id: str, query: str, limit: int = 5) -> list[str]:
        if not (query or "").strip():
            return []
        try:
            res = self.client.search(query, filters={"user_id": user_id},
                                     top_k=limit)
            return [str(r.get("memory", "")) for r in (res or {}).get("results") or []]
        except Exception:  # noqa: BLE001
            log.debug("mem0 search failed", exc_info=True)
            return []

    def delete(self, user_id: str, about: str) -> int:
        rows = [r for r in self._rows(user_id)
                if about.lower() in str(r.get("memory", "")).lower()]
        for r in rows:
            try:
                self.client.delete(r.get("id"))
            except Exception:  # noqa: BLE001
                log.debug("mem0 delete failed", exc_info=True)
        return len(rows)
