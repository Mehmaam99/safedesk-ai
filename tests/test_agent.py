from safedesk.run import run_agent


def test_agent_uses_policy_tool() -> None:
    assert "14 days" in run_agent("What is the refund window?")


def test_agent_uses_calculator() -> None:
    assert "102.00" in run_agent("Refund for 120 with 15% restocking fee?")