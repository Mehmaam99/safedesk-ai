"""Single entry point to run the agent."""
from __future__ import annotations

from safedesk.agent import build_agent


def run_agent(question: str, history=None, agent=None) -> str:
    agent = agent or build_agent()
    messages = list(history or []) + [("user", question)]
    out = agent.invoke({"messages": messages})
    return out["messages"][-1].content