from safedesk.ui_helpers import cost_chip, guardrail_banner, source_lines


def test_guardrail_banner_detects_known_messages() -> None:
    assert guardrail_banner("I can't help with that request.")[0] == "blocked"
    assert guardrail_banner("This needs a human agent. Please wait.")[0] == "escalated"
    assert guardrail_banner("I can't share that answer.")[0] == "withheld"
    assert guardrail_banner("Normal answer") is None


def test_cost_chip_is_zero_free_tier() -> None:
    txt = cost_chip()
    assert "$0.00" in txt
    assert "not a bill" in txt.lower()


def test_source_lines_filters_tool_events() -> None:
    lines = source_lines(["model start", "tool: search_units", "tool: get_booking", "done"])
    assert lines == ["tool: search_units", "tool: get_booking"]