from safedesk.run import run_agent


def test_agent_uses_policy_docs_tool() -> None:
    ans = run_agent("What is the standard booking hold duration policy?", thread_id="t-policy")
    assert "7 calendar days" in ans
    assert "booking_hold_sop.md" in ans


def test_agent_uses_unit_price_plan_tool() -> None:
    ans = run_agent("What is the payment plan for unit FH-5M-102?", thread_id="t-plan")
    assert "4,500,000" in ans
    assert "900,000" in ans
    assert "300,000" in ans
