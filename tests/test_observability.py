from safedesk.agent import build_agent
from safedesk.models import gateway_fallbacks, get_model
from safedesk.observability import Trace, langfuse_enabled, traced
from safedesk.user_context import UserContext


def test_trace_records_model_and_tool_steps() -> None:
    trace = Trace()
    agent = build_agent(trace=trace)
    out = agent.invoke(
        {"messages": [("user", "What is the standard booking hold duration policy?")]},
        config={"configurable": {"thread_id": "t-trace"}},
        context=UserContext(user_id="u1"),
    )
    assert "7 calendar days" in str(out["messages"][-1].content)
    kinds = {e["step"] for e in trace.events}
    assert "model" in kinds
    assert "tool:ask_inventory_policy_agent" in kinds


def test_traced_config_passthrough_without_langfuse() -> None:
    cfg = {"configurable": {"thread_id": "x"}}
    if not langfuse_enabled():
        assert traced(cfg, user_id="u1", thread_id="x") == cfg


def test_gateway_fake_and_no_fallback_default() -> None:
    assert get_model("fake")._llm_type == "fake"
    assert gateway_fallbacks() == []
