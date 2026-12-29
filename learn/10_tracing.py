from safedesk.agent import build_agent
from safedesk.observability import Trace
from safedesk.user_context import UserContext

trace = Trace()
agent = build_agent(trace=trace)
out = agent.invoke(
    {"messages": [("user", "What is the standard booking hold duration policy and next installment for B-102?")]},
    config={"configurable": {"thread_id": "demo-trace"}},
    context=UserContext(user_id="u1"),
)
for ev in trace.events:
    print(ev)
print("\nFINAL:", out["messages"][-1].content)