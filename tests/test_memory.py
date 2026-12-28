from langgraph.store.memory import InMemoryStore

from safedesk.memory import facts, save_fact


def test_save_fact_dedupes() -> None:
    store = InMemoryStore()
    assert save_fact(store, "u1", "Prefers short answers") is True
    assert save_fact(store, "u1", "Prefers short answers") is False
    assert [f["fact"] for f in facts(store, "u1")] == ["Prefers short answers"]