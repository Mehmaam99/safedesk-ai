"""Long-term memory facts per user (store) + auto write."""
from __future__ import annotations

import re
import time
import uuid

from langchain.agents.middleware import after_agent
from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field

from safedesk.user_context import UserContext

FIRST_PERSON = re.compile(r"\b(i|i'm|im|my|me|mine)\b", re.I)
CARD = re.compile(r"\b(?:\d[ -]?){13,16}\b")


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
    fact = CARD.sub("[REDACTED]", fact.strip().rstrip("."))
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


def make_memory_writer(model):
    """After each run: extract lasting user facts (structured)."""
    extractor = model.with_structured_output(MemoryUpdate)

    @after_agent
    def write_memories(state, runtime) -> None:
        store = runtime.store
        human = next((m for m in reversed(state["messages"]) if m.type == "human"), None)
        if store is None or human is None or not FIRST_PERSON.search(str(human.content)):
            return None
        user_id = runtime.context.user_id
        known = [f["fact"] for f in facts(store, user_id)]
        try:
            update = extractor.invoke(EXTRACT.format(
                known="; ".join(known) or "nothing", message=human.content))
        except Exception:  # noqa: BLE001
            return None
        for fact in update.facts:
            save_fact(store, user_id, fact, source="auto")
        return None

    return write_memories


@tool
def remember(fact: str, runtime: ToolRuntime[UserContext]) -> str:
    """Save a fact about the user when asked to remember it."""
    if runtime.store is None:
        return "Long-term memory is off."
    saved = save_fact(runtime.store, runtime.context.user_id, fact, "tool")
    return f"Saved: {fact}" if saved else f"Already known: {fact}"


@tool
def recall(runtime: ToolRuntime[UserContext]) -> str:
    """List everything remembered about the user."""
    if runtime.store is None:
        return "Long-term memory is off."
    known = facts(runtime.store, runtime.context.user_id)
    return "\n".join(f"- {f['fact']}" for f in known) or "Nothing yet."


@tool
def forget(about: str, runtime: ToolRuntime[UserContext]) -> str:
    """Forget remembered facts mentioning `about`."""
    if runtime.store is None:
        return "Long-term memory is off."
    user_id = runtime.context.user_id
    gone = [f for f in facts(runtime.store, user_id)
            if about.lower() in f["fact"].lower()]
    for f in gone:
        runtime.store.delete(("memories", user_id), f["key"])
    return f"Forgot {len(gone)} fact(s) about {about}."


MEMORY_TOOLS = [remember, recall, forget]