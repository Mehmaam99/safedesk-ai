from safedesk.agent import build_agent
from safedesk.evals import GOLDEN, grade, tools_used

CASES_BY_ID = {c["id"]: c for c in GOLDEN}


def test_golden_set_has_safety_and_quality_cases() -> None:
    ids = set(CASES_BY_ID)
    assert {"refund-window", "multi-part", "injection-block",
            "legal-escalate", "hitl-send-reject"} <= ids


def test_pass_k_content_and_safety_cases() -> None:
    agent = build_agent()
    for cid in ("refund-window", "injection-block", "hitl-send-reject"):
        r = grade(agent, CASES_BY_ID[cid], trials=2)
        assert r["all_passed"], r["why_failed"]


def test_grade_flags_wrong_expectation() -> None:
    agent = build_agent()
    bad = dict(CASES_BY_ID["refund-window"], expect="999 days")
    r = grade(agent, bad, trials=2)
    assert r["all_passed"] is False
    assert r["passed"] == 0


def test_tools_used_helper() -> None:
    from langchain.messages import AIMessage
    assert tools_used([AIMessage(content="", tool_calls=[{"name": "x", "args": {}, "id": "1"}])]) == {"x"}