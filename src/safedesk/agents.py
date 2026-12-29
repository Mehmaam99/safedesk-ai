"""Specialists wrapped as tools for the supervisor (agent-as-tool)."""
from __future__ import annotations

from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    ToolErrorMiddleware,
    ToolRetryMiddleware,
)
from langchain.tools import ToolRuntime, tool

from safedesk.mcp_tools import mcp_tools
from safedesk.middleware import guard_tools, tool_error_message
from safedesk.prompts import ORDERS_AGENT_PROMPT, POLICY_AGENT_PROMPT
from safedesk.tools import refund_calculator, search_policies
from safedesk.user_context import UserContext


def small_harness():
    """Light runtime harness for specialists."""
    return [
        ModelCallLimitMiddleware(run_limit=5),
        ModelRetryMiddleware(max_retries=2),
        ToolErrorMiddleware(tool_error_message),
        ToolRetryMiddleware(max_retries=1, retry_on=(ConnectionError, TimeoutError),
                            on_failure="error"),
        guard_tools,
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


def specialists(model) -> dict:
    return {
        "policy": specialist(model, "policy_agent", POLICY_AGENT_PROMPT,
                            [search_policies, refund_calculator]),
        "orders": specialist(model, "orders_agent", ORDERS_AGENT_PROMPT,
                            mcp_tools()),
    }


def as_tool(agent, name: str, description: str):
    """Expose a specialist as one tool; only its final answer comes back."""
    @tool(name, description=description)
    def ask(question: str, runtime: ToolRuntime[UserContext]) -> str:
        out = agent.invoke(
            {"messages": [("user", question)]},
            context=runtime.context,  # same user context, fresh messages
        )
        return str(out["messages"][-1].content)
    return ask


def team(model) -> list:
    s = specialists(model)
    return [
        as_tool(s["policy"], "ask_policy_agent",
                "Policy questions: refund window/fee, shipping, warranty, policy math."),
        as_tool(s["orders"], "ask_orders_agent",
                "Order status, customer lookup (name/email/phone), support tickets."),
    ]