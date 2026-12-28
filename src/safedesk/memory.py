"""Long-term memory facts per user (store)."""
from __future__ import annotations

import time
import uuid

from langchain.tools import ToolRuntime, tool

from safedesk.user_context import UserContext


def facts(store, user_id: str) -> list[dict]:
    items = store.search(("memories", user_id), limit=200)
    return sorted(({"key": i.key, **i.value} for i in items),
                  key=lambda f: f.get("created", 0))


def save_fact(store, user_id: str, fact: str, source: str = "tool") -> bool:
    fact = fact.strip().rstrip(".")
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


@tool
def remember(fact: str, runtime: ToolRuntime[UserContext]) -> str:
    """Save a fact about the user when asked to remember it."""
    if runtime.store is None:
        return "Long-term memory is off."
    user_id = runtime.context.user_id
    saved = save_fact(runtime.store, user_id, fact, "tool")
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