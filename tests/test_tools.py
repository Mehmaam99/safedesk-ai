from safedesk.tools import refund_calculator, search_policies


def test_search_policies_finds_refund_window() -> None:
    assert "14 days" in search_policies.invoke({"query": "refund window"})


def test_search_policies_ranks_relevant_doc_first_on_mixed_query() -> None:
    out = search_policies.invoke({"query": "What is the refund window and status of order #1042?"})
    assert "14 days" in out
    assert out.index("refund-policy.md") < out.index("warranty-policy.md") or "warranty-policy.md" not in out


def test_refund_calculator_exact_math() -> None:
    assert "102.00" in refund_calculator.invoke({"amount": 120, "percent": 15})