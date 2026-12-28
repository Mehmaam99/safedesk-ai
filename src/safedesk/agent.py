"""Supervisor agent: model + local + MCP tools + harness."""
from __future__ import annotations

from langchain.agents import create_agent

from safedesk.mcp_tools import mcp_tools
from safedesk.middleware import harness
from safedesk.models import get_model
from safedesk.prompts import SYSTEM_PROMPT
from safedesk.tools import refund_calculator, search_policies


def build_agent(model=None):
    model = model or get_model()
    return create_agent(
        model,
        tools=[search_policies, refund_calculator, *mcp_tools()],
        system_prompt=SYSTEM_PROMPT,
        middleware=harness(model=model),
    )