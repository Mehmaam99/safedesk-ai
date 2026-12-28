from langgraph.types import Command

from safedesk.agent import build_agent
from safedesk.user_context import UserContext

agent = build_agent()
cfg = {"configurable": {"thread_id": "demo-hitl"}}
user = UserContext()

out = agent.invoke({"messages": [("user", "Send reply to C101 subject Update body Your order shipped.")]},
                   config=cfg, context=user)
print("INTERRUPT:", out["__interrupt__"][0].value["action_requests"][0]["name"])

out2 = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config=cfg, context=user)
print(out2["messages"][-1].content)