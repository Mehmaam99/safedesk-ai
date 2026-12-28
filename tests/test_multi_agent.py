from langchain.messages import ToolMessage

from safedesk.agent import build_agent
from safedesk.run import run_agent
from safedesk.user_context import UserContext


def test_supervisor_delegates_to_both_specialists() -> None:
    agent = build_agent()
    out = agent.invoke(
        {"messages": [("user",
                       "What is the refund window and status of order #1042?")]},
        config={"configurable": {"thread_id": "t-multi"}},
        context=UserContext(user_id="u1"),
    )
    tool_names = {m.name for m in out["messages"] if isinstance(m, ToolMessage)}
    assert "ask_policy_agent" in tool_names
    assert "ask_orders_agent" in tool_names
    final = str(out["messages"][-1].content)
    assert "14 days" in final
    assert "shipped" in final


def test_policy_delegation_keeps_calculator_math() -> None:
    assert "102.00" in run_agent("Refund for 120 with 15% restocking fee?", thread_id="t-math")


def test_orders_delegation_returns_order_status() -> None:
    assert "shipped" in run_agent("What is the status of order #1042?", thread_id="t-ord")