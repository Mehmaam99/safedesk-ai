"""Supervisor agent: model + tools + harness + memory state."""
from __future__ import annotations

from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from safedesk.mcp_tools import mcp_tools
from safedesk.memory import MEMORY_TOOLS, make_memory_writer
from safedesk.middleware import harness
from safedesk.models import get_model
from safedesk.prompts import SYSTEM_PROMPT
from safedesk.tools import refund_calculator, search_policies
from safedesk.user_context import UserContext


def build_agent(model=None, checkpointer=None, store=None):
    model = model or get_model()
    return create_agent(
        model,
        tools=[search_policies, refund_calculator, *MEMORY_TOOLS, *mcp_tools()],
        system_prompt=SYSTEM_PROMPT,
        middleware=[*harness(model=model), make_memory_writer(model)],
        context_schema=UserContext,
        checkpointer=checkpointer or InMemorySaver(),
        store=store or InMemoryStore(),
    )