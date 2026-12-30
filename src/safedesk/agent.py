"""Supervisor agent: delegates to specialists + guardrails + HITL."""
from __future__ import annotations

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from safedesk.agents import team
from safedesk.guardrails import guardrails
from safedesk.memory import MEMORY_TOOLS, make_memory_recall, make_memory_writer
from safedesk.middleware import harness
from safedesk.models import gateway_fallbacks, get_model
from safedesk.prompts import SUPERVISOR_PROMPT
from safedesk.tools import (
    apply_discount,
    create_booking_hold,
    create_escalation_ticket,
    send_customer_reply,
)
from safedesk.user_context import UserContext

RISKY_TOOLS = {
    "send_customer_reply": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "description": "Review this customer reply before it is sent.",
    },
    "create_booking_hold": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "description": "Review this booking hold action before it is recorded.",
    },
    "apply_discount": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "description": "Review this discount/concession before it is applied.",
    },
    "create_escalation_ticket": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "description": "Review this escalation ticket before it is created.",
    },
}


def build_agent(model=None, checkpointer=None, store=None, classifier=None, trace=None):
    model = model or get_model()
    return create_agent(
        model,
        tools=[
            *team(model),
            send_customer_reply,
            create_booking_hold,
            apply_discount,
            create_escalation_ticket,
            *MEMORY_TOOLS,
        ],
        system_prompt=SUPERVISOR_PROMPT,
        middleware=[
            *([trace] if trace is not None else []),
            *guardrails(classifier),
            HumanInTheLoopMiddleware(interrupt_on=RISKY_TOOLS),
            *gateway_fallbacks(),
            *harness(model=model),
            make_memory_recall(),
            make_memory_writer(model),
        ],
        context_schema=UserContext,
        checkpointer=checkpointer or InMemorySaver(),
        store=store or InMemoryStore(),
    )
