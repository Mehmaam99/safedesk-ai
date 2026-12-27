from safedesk.run import run_agent


def test_agent_uses_order_mcp() -> None:
    assert "shipped" in run_agent("What is the status of order #1042?")


def test_agent_uses_customer_mcp() -> None:
    assert "ali.khan@example.com" in run_agent("What is Ali's email?")