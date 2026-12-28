from langgraph.types import Command

from safedesk.agent import build_agent
from safedesk.user_context import UserContext


def test_send_reply_requires_approval() -> None:
    agent = build_agent()
    out = agent.invoke(
        {"messages": [("user", "Send reply to C101 subject Update body Your order shipped.")]},
        config={"configurable": {"thread_id": "t-hitl"}},
        context=UserContext(user_id="u1"),
    )
    assert "__interrupt__" in out
    req = out["__interrupt__"][0].value
    assert req["action_requests"][0]["name"] == "send_customer_reply"

    out2 = agent.invoke(
        Command(resume={"decisions": [{"type": "approve"}]}),
        config={"configurable": {"thread_id": "t-hitl"}},
        context=UserContext(user_id="u1"),
    )
    assert "__interrupt__" not in out2
    assert any("Reply ready for C101" in str(m.content) for m in out2["messages"])