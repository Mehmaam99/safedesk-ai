from safedesk.run import run_agent


def test_agent_uses_booking_mcp() -> None:
    ans = run_agent(
        "What is the next installment amount and due date for booking B-102?",
        thread_id="t-mcp-b",
    )
    assert "300,000" in ans
    assert "2027-01-15" in ans


def test_agent_uses_customer_mcp() -> None:
    ans = run_agent("What is the email of customer Ali?", thread_id="t-mcp-c")
    assert "ali.khan@example.com" in ans
