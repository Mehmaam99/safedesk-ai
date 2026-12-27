from safedesk.tools import refund_calculator, search_policies


def test_search_policies_finds_refund_window() -> None:
    assert "14 days" in search_policies.invoke({"query": "refund window"})


def test_refund_calculator_exact_math() -> None:
    assert "102.00" in refund_calculator.invoke({"amount": 120, "percent": 15})