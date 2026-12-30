"""PropDesk multi-agent team: PropDesk specialists wrapped as tools for the supervisor.

Design (agent-as-tool):
- Each specialist gets ONLY the tools its role needs (least-privilege context/tool
  isolation): inventory_policy cannot read customer PII, booking_customer cannot
  search inventory prices, comms_escalation can only draft text (no DB access).
- Only each specialist's FINAL answer returns to the supervisor (inner tool
  messages never enter supervisor state).
- runtime.context (UserContext) is propagated unchanged into every sub-agent.
"""
from __future__ import annotations

from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    ToolErrorMiddleware,
    ToolRetryMiddleware,
)
from langchain.tools import ToolRuntime, tool

from safedesk.comms_tools import COMMS_TOOLS
from safedesk.mcp_tools import mcp_tools_for
from safedesk.middleware import enforce_rbac, guard_tools, tool_error_message
from safedesk.prompts import (
    BOOKING_CUSTOMER_PROMPT,
    COMMS_ESCALATION_PROMPT,
    INVENTORY_POLICY_PROMPT,
)
from safedesk.user_context import UserContext

# Least-privilege tool allowlists (matched by tool name + MCP server origin)
INVENTORY_DB_TOOLS = frozenset({"search_units", "get_unit_price_plan"})
POLICY_DOC_TOOLS = frozenset({"list_policy_docs", "read_policy_doc", "search_policy_docs"})
BOOKING_DB_TOOLS = frozenset({
    "find_customer_by_name",
    "get_booking",
    "get_installments",
    "get_customer_bookings",
    "get_customer_notes",
})

DELEGATE_TOOLS = {
    "inventory_policy": "ask_inventory_policy_agent",
    "booking_customer": "ask_booking_customer_agent",
    "comms_escalation": "ask_comms_escalation_agent",
}


def small_harness():
    """Light runtime harness for specialists (bounded, retry-safe)."""
    return [
        ModelCallLimitMiddleware(run_limit=8),
        ModelRetryMiddleware(max_retries=2),
        ToolErrorMiddleware(tool_error_message),
        ToolRetryMiddleware(max_retries=1, retry_on=(ConnectionError, TimeoutError),
                            on_failure="error"),
        guard_tools,
        enforce_rbac,
    ]


def specialist(model, name: str, prompt: str, tools: list):
    return create_agent(
        model,
        tools=tools,
        name=name,
        system_prompt=prompt,
        middleware=small_harness(),
        context_schema=UserContext,
    )


def _pick(db_names: set[str] | frozenset[str], doc_names: frozenset[str] = frozenset()) -> list:
    db_tools = mcp_tools_for(["propdesk_db"])
    doc_tools = mcp_tools_for(["propdesk_docs"])
    return (
        [t for t in db_tools if t.name in db_names]
        + [t for t in doc_tools if t.name in doc_names]
    )


def specialist_tool_map() -> dict[str, list]:
    """Least-privilege tool lists per specialist (also used by tests/docs)."""
    return {
        "inventory_policy": _pick(INVENTORY_DB_TOOLS, POLICY_DOC_TOOLS),
        "booking_customer": _pick(BOOKING_DB_TOOLS),
        "comms_escalation": list(COMMS_TOOLS),
    }


def specialists(model) -> dict:
    tmap = specialist_tool_map()
    return {
        "inventory_policy": specialist(
            model, "inventory_policy_agent", INVENTORY_POLICY_PROMPT,
            tmap["inventory_policy"],
        ),
        "booking_customer": specialist(
            model, "booking_customer_agent", BOOKING_CUSTOMER_PROMPT,
            tmap["booking_customer"],
        ),
        "comms_escalation": specialist(
            model, "comms_escalation_agent", COMMS_ESCALATION_PROMPT,
            tmap["comms_escalation"],
        ),
    }


def specialist_child_config(parent_config: dict | None, name: str) -> dict:
    """Propagate callbacks/tags/session to a specialist run (FR-05).

    Keeps inner model/tool spans inside the supervisor's Langfuse trace while
    tagging them with the specialist name; avoids copying parent `configurable`
    (no checkpointer/thread collisions for stateless sub-agents).
    """
    parent = parent_config or {}
    parent_md = dict(parent.get("metadata") or {})
    raw_tags = [
        *(parent.get("tags") or []),
        *(parent_md.get("langfuse_tags") or []),
    ]
    merged_tags = list(dict.fromkeys([*raw_tags, name, "specialist"]))
    child_md = {**parent_md, "specialist": name, "langfuse_tags": merged_tags}
    child: dict = {
        "run_name": name,
        "tags": merged_tags,
        "metadata": child_md,
    }
    if parent.get("callbacks"):
        child["callbacks"] = parent["callbacks"]
    return child


def as_tool(agent, name: str, description: str):
    """Expose a specialist as one tool; only its final answer comes back."""
    @tool(name, description=description)
    def ask(question: str, runtime: ToolRuntime[UserContext]) -> str:
        out = agent.invoke(
            {"messages": [("user", question)]},
            config=specialist_child_config(runtime.config, name),
            context=runtime.context,  # same user context, fresh messages
        )
        return str(out["messages"][-1].content)
    return ask


def team(model) -> list:
    s = specialists(model)
    return [
        as_tool(
            s["inventory_policy"],
            DELEGATE_TOOLS["inventory_policy"],
            "Units availability, marla/plot/apartment prices, payment plans, and "
            "policy/SOP questions (refund deductions, hold duration, discount rules, "
            "possession/handover policy).",
        ),
        as_tool(
            s["booking_customer"],
            DELEGATE_TOOLS["booking_customer"],
            "Bookings (B-102), installments/due dates/overdue, customer lookup by "
            "name or ID (CU-101), contact details and customer notes.",
        ),
        as_tool(
            s["comms_escalation"],
            DELEGATE_TOOLS["comms_escalation"],
            "Draft customer WhatsApp/SMS/email messages (English or Roman Urdu), "
            "draft escalation summaries for human leads, and draft GitHub/engineering "
            "issues. Draft only — never sends.",
        ),
    ]
