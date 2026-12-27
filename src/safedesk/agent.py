"""Supervisor agent: model + local tools."""
from __future__ import annotations

from langchain.agents import create_agent

from safedesk.models import get_model
from safedesk.prompts import SYSTEM_PROMPT
from safedesk.tools import refund_calculator, search_policies


def build_agent(model=None):
    return create_agent(
        model or get_model(),
        tools=[search_policies, refund_calculator],
        system_prompt=SYSTEM_PROMPT,
    )