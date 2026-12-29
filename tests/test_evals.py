import pytest

from safedesk import evals
from safedesk.agent import build_agent
from safedesk.evals import GOLDEN, grade, tools_used

CASES_BY_ID = {c["id"]: c for c in GOLDEN}


@pytest.fixture(autouse=True)
def _no_external_langfuse_scores(monkeypatch):
    """Unit tests must never push scores to a real Langfuse project in .env."""
    monkeypatch.setattr(evals, "score", lambda *args, **kwargs: None)


def test_golden_set_has_safety_and_quality_cases() -> None:
    ids = set(CASES_BY_ID)
    assert {"policy-hold", "installment-due", "multi-part", "comms-draft",
            "injection-block", "legal-escalate", "hitl-send-reject"} <= ids


def test_pass_k_content_and_safety_cases() -> None:
    agent = build_agent()
    for cid in ("policy-hold", "installment-due", "injection-block", "hitl-send-reject"):
        r = grade(agent, CASES_BY_ID[cid], trials=2)
        assert r["all_passed"], r["why_failed"]


def test_grade_flags_wrong_expectation() -> None:
    agent = build_agent()
    bad = dict(CASES_BY_ID["policy-hold"], expect="999 days")
    r = grade(agent, bad, trials=2)
    assert r["all_passed"] is False
    assert r["passed"] == 0


def test_tools_used_helper() -> None:
    from langchain.messages import AIMessage
    assert tools_used([AIMessage(content="", tool_calls=[{"name": "x", "args": {}, "id": "1"}])]) == {"x"}


def test_remote_eval_observability_only_for_real_models(monkeypatch) -> None:
    import dataclasses

    from safedesk.config import settings

    monkeypatch.setattr(evals, "langfuse_enabled", lambda: True)
    monkeypatch.setattr(evals, "settings", dataclasses.replace(settings, model="fake"))
    assert evals.remote_eval_observability() is False
    monkeypatch.setattr(
        evals, "settings", dataclasses.replace(settings, model="groq:openai/gpt-oss-120b")
    )
    assert evals.remote_eval_observability() is True
