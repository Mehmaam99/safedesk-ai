"""Agent loop demo: human -> ai(tool call) -> tool -> ai."""
from safedesk.agent import build_agent

agent = build_agent()
out = agent.invoke({"messages": [("user", "What is the standard booking hold duration policy?")]})
for m in out["messages"]:
    text = str(m.content).replace("\n", " ")[:120]
    print(f"{m.type:>5}: {text or '(tool call)'}")