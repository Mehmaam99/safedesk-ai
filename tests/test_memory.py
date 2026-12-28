from langgraph.store.memory import InMemoryStore

from safedesk.agent import build_agent
from safedesk.memory import facts, save_fact
from safedesk.user_context import UserContext


def test_save_fact_dedupes() -> None:
    store = InMemoryStore()
    assert save_fact(store, "u1", "Prefers short answers") is True
    assert save_fact(store, "u1", "Prefers short answers") is False
    assert [f["fact"] for f in facts(store, "u1")] == ["Prefers short answers"]


def test_auto_memory_extracts_fact() -> None:
    store = InMemoryStore()
    agent = build_agent(store=store)
    agent.invoke({"messages": [("user", "I prefer short answers")]},
                 config={"configurable": {"thread_id": "t1"}},
                 context=UserContext(user_id="u1"))
    saved = [f["fact"].lower() for f in facts(store, "u1")]
    assert any("short" in f for f in saved)