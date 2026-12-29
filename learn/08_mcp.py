from safedesk.mcp_tools import mcp_status, mcp_tools
from safedesk.run import run_agent

for s in mcp_status():
    print(s)
print("tools:", [t.name for t in mcp_tools()])
print(run_agent("What is the next installment for booking B-102?"))