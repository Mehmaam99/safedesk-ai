"""Long-term memory: provider abstraction (LangGraph store or Mem0) + tools.

FR-06: `get_provider(store)` returns a Mem0-backed provider when
MEM0_ENABLED=true (local Qdrant + fastembed + Groq, all $0 — see
mem0_memory.py), otherwise the deterministic store-based provider used by
CI/fake mode. Tools, the auto-writer and the pre-run recall middleware all
talk to the same `MemoryProvider` interface, so behavior is identical offline.
"""
from __future__ import annotations

import logging
import re
import time
import uuid

from langchain.agents.middleware import after_agent, wrap_model_call
from langchain.messages import SystemMessage
from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field

from safedesk.config import settings
from safedesk.user_context import UserContext

log = logging.getLogger(__name__)

FIRST_PERSON = re.compile(r"\b(i|i'm|im|my|me|mine)\b", re.I)
# 13-16 digits with optional separators between digits (never eats the
# trailing space, so "4111 1111 1111 1111 on file" -> "[REDACTED] on file")
CARD = re.compile(r"\b(?:\d(?:[ -](?=\d))?){13,16}\b")
RECALL_HEADER = "Known user preferences (from long-term memory):"


def redact_fact(fact: str) -> str:
    """Strip card-like numbers before anything is remembered."""
    return CARD.sub("[REDACTED]", (fact or "").strip().rstrip("."))


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z]{4,}", (text or "").lower()))


class MemoryUpdate(BaseModel):
    facts: list[str] = Field(default_factory=list)


EXTRACT = """Read the user's message and list lasting facts about the user.
Only facts they stated about themselves. Skip questions and one-off requests.
Already known: {known}
User's message: {message}"""


def facts(store, user_id: str) -> list[dict]:
    items = store.search(("memories", user_id), limit=200)
    return sorted(({"key": i.key, **i.value} for i in items),
                  key=lambda f: f.get("created", 0))


def save_fact(store, user_id: str, fact: str, source: str = "tool") -> bool:
    fact = redact_fact(fact)
    known = {f["fact"].lower() for f in facts(store, user_id)}
    if not fact or fact.lower() in known:
        return False
    store.put(("memories", user_id), uuid.uuid4().hex,
              {"fact": fact, "source": source, "created": time.time()})
    return True


def save_thread(store, user_id: str, thread_id: str, title: str) -> None:
    store.put(("threads", user_id), thread_id,
              {"title": title[:40], "updated": time.time()})


def threads(store, user_id: str) -> list[dict]:
    items = store.search(("threads", user_id), limit=100)
    return sorted(({"id": i.key, **i.value} for i in items),
                  key=lambda t: -t["updated"])


class MemoryProvider:
    """Long-term memory surface used by tools, auto-writer and recall injection."""

    def add(self, user_id: str, fact: str, source: str = "tool") -> bool:
        raise NotImplementedError

    def list(self, user_id: str) -> list[str]:
        raise NotImplementedError

    def search(self, user_id: str, query: str, limit: int = 5) -> list[str]:
        raise NotImplementedError

    def delete(self, user_id: str, about: str) -> int:
        raise NotImplementedError


class StoreMemoryProvider(MemoryProvider):
    """Deterministic LangGraph-store provider (default; CI/fake mode)."""

    def __init__(self, store) -> None:
        self.store = store

    def add(self, user_id: str, fact: str, source: str = "tool") -> bool:
        if self.store is None:
            return False
        return save_fact(self.store, user_id, fact, source)

    def list(self, user_id: str) -> list[str]:
        if self.store is None:
            return []
        return [f["fact"] for f in facts(self.store, user_id)]

    def search(self, user_id: str, query: str, limit: int = 5) -> list[str]:
        """Token-overlap match (deterministic stand-in for vector search)."""
        q_tokens = _tokens(query)
        if not q_tokens:
            return []
        hits = [f for f in self.list(user_id) if q_tokens & _tokens(f)]
        return hits[:limit]

    def delete(self, user_id: str, about: str) -> int:
        if self.store is None:
            return 0
        gone = [f for f in facts(self.store, user_id)
                if about.lower() in f["fact"].lower()]
        for f in gone:
            self.store.delete(("memories", user_id), f["key"])
        return len(gone)


def get_provider(store) -> MemoryProvider:
    """Mem0-backed provider when MEM0_ENABLED=true, else store-backed.

    Mem0 imports stay lazy so CI (MODEL=fake, no MEM0 env) never touches
    Qdrant/fastembed and stays fast + fully offline.
    """
    if settings.mem0_enabled:
        try:
            from safedesk.mem0_memory import Mem0Provider, get_mem0_client

            return Mem0Provider(get_mem0_client())
        except Exception:  # noqa: BLE001
            log.warning("Mem0 unavailable; using store memory", exc_info=True)
    return StoreMemoryProvider(store)


@tool
def remember_preference(fact: str, runtime: ToolRuntime[UserContext]) -> str:
    """Save a durable preference or fact about the user when asked to remember it."""
    if runtime.store is None and not settings.mem0_enabled:
        return "Long-term memory is off."
    saved = get_provider(runtime.store).add(runtime.context.user_id, fact, "tool")
    return f"Saved: {fact}" if saved else f"Already known: {fact}"


@tool
def recall_about_user(runtime: ToolRuntime[UserContext]) -> str:
    """List everything remembered about the current user."""
    if runtime.store is None and not settings.mem0_enabled:
        return "Long-term memory is off."
    known = get_provider(runtime.store).list(runtime.context.user_id)
    return "\n".join(f"- {f}" for f in known) or "Nothing yet."


@tool
def forget_fact(about: str, runtime: ToolRuntime[UserContext]) -> str:
    """Forget remembered facts that mention `about`."""
    if runtime.store is None and not settings.mem0_enabled:
        return "Long-term memory is off."
    gone = get_provider(runtime.store).delete(runtime.context.user_id, about)
    return f"Forgot {gone} fact(s) about {about}."


MEMORY_TOOLS = [remember_preference, recall_about_user, forget_fact]


def make_memory_writer(model):
    """After each run: extract lasting user facts (structured) into the provider."""
    extractor = model.with_structured_output(MemoryUpdate)

    @after_agent
    def write_memories(state, runtime) -> None:
        store = runtime.store
        human = next((m for m in reversed(state["messages"]) if m.type == "human"), None)
        if human is None or not FIRST_PERSON.search(str(human.content)):
            return None
        provider = get_provider(store)
        if isinstance(provider, StoreMemoryProvider) and provider.store is None:
            return None
        user_id = runtime.context.user_id
        known = provider.list(user_id)
        try:
            update = extractor.invoke(EXTRACT.format(
                known="; ".join(known) or "nothing", message=human.content))
        except Exception:  # noqa: BLE001
            return None
        for fact in update.facts:
            provider.add(user_id, fact, source="auto")
        return None

    return write_memories


def make_memory_recall():
    """FR-06: inject remembered preferences into every model call.

    The injected text lives on the model request only — thread state and the
    checkpointer stay clean, so nothing is stored twice.
    """
    limit = settings.mem0_recall_top_k

    @wrap_model_call
    def recall_context(request, handler):
        try:
            ctx = request.runtime.context
            user_id = getattr(ctx, "user_id", "") if ctx is not None else ""
            if not user_id:
                return handler(request)
            messages = request.state.get("messages") or []
            human = next((m for m in reversed(messages)
                          if getattr(m, "type", None) == "human"), None)
            if human is None:
                return handler(request)
            provider = get_provider(request.runtime.store)
            if isinstance(provider, StoreMemoryProvider) and provider.store is None:
                return handler(request)
            hits = [h for h in provider.search(user_id, str(human.content),
                                                limit=limit) if h][:limit]
            if not hits:
                return handler(request)
            snippet = RECALL_HEADER + "\n" + "\n".join(f"- {h}" for h in hits)
            base = request.system_message.content if request.system_message else ""
            if RECALL_HEADER in base:
                return handler(request)
            request = request.override(
                system_message=SystemMessage(f"{base}\n\n{snippet}".strip())
            )
        except Exception:  # noqa: BLE001
            log.debug("memory recall injection skipped", exc_info=True)
        return handler(request)

    return recall_context
