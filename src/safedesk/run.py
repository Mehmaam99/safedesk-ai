"""Run the agent with thread/user context."""
from __future__ import annotations

from safedesk.agent import build_agent
from safedesk.user_context import UserContext


def run_agent(question: str, history=None, agent=None, thread_id: str = "demo",
              user: UserContext | None = None) -> str:
    agent = agent or build_agent()
    user = user or UserContext()
    messages = list(history or []) + [("user", question)]
    out = agent.invoke(
        {"messages": messages},
        config={"configurable": {"thread_id": thread_id}},
        context=user,
    )
    return out["messages"][-1].content