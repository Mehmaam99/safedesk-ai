"""Supervisor agent: model + tools + harness + memory + guardrails + HITL."""
from __future__ import annotations

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from safedesk.guardrails import guardrails
from safedesk.mcp_tools import mcp_tools
from safedesk.memory import MEMORY_TOOLS, make_memory_writer
from safedesk.middleware import harness
from safedesk.models import get_model
from safedesk.prompts import SYSTEM_PROMPT
from safedesk.tools import refund_calculator, search_policies, send_customer_reply
from safedesk.user_context import UserContext

RISKY_TOOLS = {
    "send_customer_reply": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "description": "Review this customer reply before it is sent.",
    }
}


def build_agent(model=None, checkpointer=None, store=None, classifier=None):
    model = model or get_model()
    return create_agent(
        model,
        tools=[search_policies, refund_calculator, send_customer_reply, *MEMORY_TOOLS, *mcp_tools()],
        system_prompt=SYSTEM_PROMPT,
        middleware=[
            *guardrails(classifier),
            HumanInTheLoopMiddleware(interrupt_on=RISKY_TOOLS),
            *harness(model=model),
            make_memory_writer(model),
        ],
        context_schema=UserContext,
        checkpointer=checkpointer or InMemorySaver(),
        store=store or InMemoryStore(),
    )