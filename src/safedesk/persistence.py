"""SQLite persistence: checkpointer (threads) + store (user facts)."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.sqlite import SqliteStore

from safedesk.config import ROOT, settings


@dataclass
class State:
    checkpointer: SqliteSaver
    store: SqliteStore


def open_state(cfg=settings) -> State:
    chats = ROOT / cfg.db_path
    chats.parent.mkdir(parents=True, exist_ok=True)
    memory = chats.with_name(chats.stem + "-memory.sqlite")
    checkpointer = SqliteSaver(sqlite3.connect(str(chats), check_same_thread=False))
    store = SqliteStore(sqlite3.connect(
        str(memory), check_same_thread=False, isolation_level=None))
    store.setup()
    return State(checkpointer=checkpointer, store=store)