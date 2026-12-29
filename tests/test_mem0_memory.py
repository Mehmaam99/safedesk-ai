"""FR-06 tests: Mem0 provider routing, local-$0 config, CRUD, tools, recall.

All tests run offline (no Qdrant, no Groq, no network): Mem0 itself is
exercised through a stub client behind the same provider interface.
"""
from __future__ import annotations

import dataclasses
import uuid

from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.store.memory import InMemoryStore

from safedesk import mem0_memory as mem0_mod
from safedesk import memory as memory_mod
from safedesk.agent import build_agent
from safedesk.config import settings
from safedesk.fake_model import FakeModel
from safedesk.mem0_memory import Mem0Provider, build_mem0_config, embed_dims_for
from safedesk.memory import (
    StoreMemoryProvider,
    get_provider,
    redact_fact,
    save_fact,
)
from safedesk.user_context import UserContext


class StubMem0Client:
    """In-memory stand-in for mem0.Memory (no network, no Qdrant, no LLM)."""

    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.added: list[dict] = []

    def add(self, messages, *, user_id, infer=True, metadata=None, **kwargs):
        assert infer is False, "explicit facts must not trigger an LLM call"
        self.added.append({"fact": messages, "infer": infer})
        row = {"id": f"m{len(self.rows) + 1}", "memory": messages, "user_id": user_id}
        self.rows.append(row)
        return {"results": [{"id": row["id"], "memory": messages, "event": "ADD"}]}

    def get_all(self, *, filters=None, top_k=20, **kwargs):
        uid = (filters or {}).get("user_id")
        return {"results": [r for r in self.rows if r["user_id"] == uid][:top_k]}

    def search(self, query, *, filters=None, top_k=5, **kwargs):
        uid = (filters or {}).get("user_id")
        q = (query or "").lower()
        hits = [r for r in self.rows if r["user_id"] == uid and q
                and q in r["memory"].lower()]
        return {"results": hits[:top_k]}

    def delete(self, memory_id, **kwargs):
        before = len(self.rows)
        self.rows = [r for r in self.rows if r["id"] != memory_id]
        if len(self.rows) == before:
            raise ValueError("memory not found")


class ScriptedModel(FakeModel):
    """FakeModel whose next AIMessages come from a list (drives real tools)."""

    script: list = []

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.script:
            return ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


class SystemProbeModel(FakeModel):
    """Echoes the system message it received (to observe recall injection)."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        system = next((m.content for m in messages if m.type == "system"), "")
        return ChatResult(generations=[ChatGeneration(
            message=AIMessage(content=f"SYSTEM::{system}"))])


def _call(name: str, args: dict) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args,
                                             "id": "c" + uuid.uuid4().hex[:8]}])


def test_redact_fact_strips_card_numbers() -> None:
    assert redact_fact("My card is 4111 1111 1111 1111.") == "My card is [REDACTED]"
    assert redact_fact("  likes Urdu replies  ") == "likes Urdu replies"
    assert redact_fact("") == ""


def test_build_mem0_config_all_local_free() -> None:
    cfg = dataclasses.replace(settings, groq_api_key="sk-test-not-real")
    conf = build_mem0_config(cfg)

    assert conf["llm"]["provider"] == "groq"
    assert conf["llm"]["config"]["model"] == cfg.mem0_llm_model
    assert conf["llm"]["config"]["api_key"] == "sk-test-not-real"

    assert conf["embedder"]["provider"] == "fastembed"
    assert conf["embedder"]["config"]["model"] == "sentence-transformers/all-MiniLM-L6-v2"

    assert conf["vector_store"]["provider"] == "qdrant"
    vs = conf["vector_store"]["config"]
    assert vs["path"] == cfg.mem0_qdrant_path
    assert vs["on_disk"] is True
    assert vs["embedding_model_dims"] == 384
    assert vs["collection_name"] == cfg.mem0_collection
    assert conf["history_db_path"] == cfg.mem0_history_db_path

    # nothing in the vector-store config points at a paid/cloud service
    assert "https://" not in str(vs).lower()
    assert embed_dims_for("sentence-transformers/all-MiniLM-L6-v2") == 384
    assert embed_dims_for("thenlper/gte-large") == 1024


def test_get_provider_off_by_default_uses_store(monkeypatch) -> None:
    monkeypatch.setattr(
        memory_mod, "settings",
        dataclasses.replace(settings, mem0_enabled=False),
    )
    store = InMemoryStore()
    provider = get_provider(store)
    assert isinstance(provider, StoreMemoryProvider)
    assert provider.store is store


def test_get_provider_uses_mem0_when_enabled(monkeypatch) -> None:
    monkeypatch.setattr(
        memory_mod, "settings",
        dataclasses.replace(settings, mem0_enabled=True),
    )
    stub = StubMem0Client()
    monkeypatch.setattr(mem0_mod, "get_mem0_client", lambda: stub)
    provider = get_provider(None)
    assert isinstance(provider, Mem0Provider)
    assert provider.client is stub


def test_mem0_provider_crud_with_stub() -> None:
    provider = Mem0Provider(StubMem0Client())
    stub = provider.client

    assert provider.add("u1", "Client prefers Urdu replies")
    assert provider.add("u1", "Client prefers Urdu replies") is False  # dedupe
    assert provider.add("u1", "Card 4111 1111 1111 1111 on file")
    assert len(stub.added) == 2

    assert provider.list("u1") == [
        "Client prefers Urdu replies",
        "Card [REDACTED] on file",
    ]
    assert provider.list("u2") == []

    assert provider.search("u1", "urdu") == ["Client prefers Urdu replies"]
    assert provider.search("u1", "") == []

    assert provider.delete("u1", "Card") == 1
    assert provider.list("u1") == ["Client prefers Urdu replies"]


def test_store_provider_search_token_overlap() -> None:
    provider = StoreMemoryProvider(InMemoryStore())
    assert provider.add("u1", "Prefers Urdu replies on WhatsApp") is True
    assert provider.add("u1", "Prefers Urdu replies on WhatsApp") is False
    assert provider.search(
        "u1", "send an urdu whatsapp message to the client"
    ) == ["Prefers Urdu replies on WhatsApp"]
    assert provider.search("u1", "installment schedule for B-102") == []


def test_memory_tools_cross_thread_persistence() -> None:
    """Plan FR-06 done-when: a fact saved in one thread is recalled in another."""
    store = InMemoryStore()
    ctx = UserContext(user_id="staff-1")

    sm1 = ScriptedModel()
    agent1 = build_agent(model=sm1, store=store)
    sm1.script.append(_call("remember_preference",
                            {"fact": "Client Ali prefers Urdu WhatsApp replies"}))
    out1 = agent1.invoke(
        {"messages": [("user", "Please remember: client Ali prefers Urdu WhatsApp replies")]},
        config={"configurable": {"thread_id": "t1"}}, context=ctx,
    )
    tool1 = [m for m in out1["messages"] if m.type == "tool"][-1]
    assert "Saved:" in tool1.content

    # brand-new agent + thread, same store -> fact survives
    sm2 = ScriptedModel()
    agent2 = build_agent(model=sm2, store=store)
    sm2.script.append(_call("recall_about_user", {}))
    out2 = agent2.invoke(
        {"messages": [("user", "What do you remember about preferences?")]},
        config={"configurable": {"thread_id": "t2"}}, context=ctx,
    )
    tool2 = [m for m in out2["messages"] if m.type == "tool"][-1]
    assert "Client Ali prefers Urdu WhatsApp replies" in tool2.content

    sm3 = ScriptedModel()
    agent3 = build_agent(model=sm3, store=store)
    sm3.script.append(_call("forget_fact", {"about": "Urdu"}))
    out3 = agent3.invoke(
        {"messages": [("user", "Forget the Urdu preference please")]},
        config={"configurable": {"thread_id": "t3"}}, context=ctx,
    )
    tool3 = [m for m in out3["messages"] if m.type == "tool"][-1]
    assert "Forgot 1 fact(s)" in tool3.content


def test_recall_middleware_injects_known_facts() -> None:
    store = InMemoryStore()
    save_fact(store, "staff-9", "Prefers Urdu replies on WhatsApp")
    agent = build_agent(model=SystemProbeModel(), store=store)
    out = agent.invoke(
        {"messages": [("user", "Please draft an Urdu reply for the customer")]},
        config={"configurable": {"thread_id": "mr-1"}},
        context=UserContext(user_id="staff-9"),
    )
    text = str(out["messages"][-1].content)
    assert memory_mod.RECALL_HEADER in text
    assert "Prefers Urdu replies on WhatsApp" in text

    # fresh user/store -> no injection
    agent2 = build_agent(model=SystemProbeModel(), store=InMemoryStore())
    out2 = agent2.invoke(
        {"messages": [("user", "Please draft an Urdu reply for the customer")]},
        config={"configurable": {"thread_id": "mr-2"}},
        context=UserContext(user_id="staff-10"),
    )
    assert memory_mod.RECALL_HEADER not in str(out2["messages"][-1].content)
