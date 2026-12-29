from langchain.messages import ToolMessage

from safedesk.agent import build_agent
from safedesk.user_context import UserContext

agent = build_agent()
out = agent.invoke(
    {"messages": [("user", "What is the standard booking hold duration policy and next installment for B-102?")]},
    config={"configurable": {"thread_id": "demo-multi"}},
    context=UserContext(user_id="u1"),
)
for m in out["messages"]:
    if isinstance(m, ToolMessage):
        print(f"[tool: {m.name}] -> {str(m.content)[:80]}...")
print("\nFINAL:", out["messages"][-1].content)