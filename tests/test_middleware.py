from langchain.agents.middleware import (
    ContextEditingMiddleware,
    ModelCallLimitMiddleware,
    PIIMiddleware,
    SummarizationMiddleware,
    ToolErrorMiddleware,
    ToolRetryMiddleware,
)
from langchain.messages import ToolMessage

from safedesk.middleware import harness, is_private_url
from safedesk.models import get_model


def test_private_url_blocked() -> None:
    assert is_private_url("http://127.0.0.1:8000")
    assert is_private_url("http://localhost/admin")


def test_harness_has_core_layers() -> None:
    kinds = {type(x) for x in harness(model=get_model("fake"))}
    assert PIIMiddleware in kinds
    assert ModelCallLimitMiddleware in kinds
    assert ToolErrorMiddleware in kinds
    assert ContextEditingMiddleware in kinds
    assert SummarizationMiddleware in kinds


def test_harness_tool_retry_runs_before_error_handler() -> None:
    # ToolErrorMiddleware must be OUTER (earlier in list) than ToolRetryMiddleware,
    # otherwise it converts TimeoutError into a ToolMessage and retry never fires.
    layers = harness(model=get_model("fake"))
    error_idx = next(i for i, x in enumerate(layers) if isinstance(x, ToolErrorMiddleware))
    retry_idx = next(i for i, x in enumerate(layers) if isinstance(x, ToolRetryMiddleware))
    assert error_idx < retry_idx


def test_harness_retries_transient_tool_errors() -> None:
    from langchain.agents import create_agent
    from langchain.messages import AIMessage
    from langchain_core.tools import tool

    from safedesk.fake_model import FakeModel

    calls = {"n": 0}

    @tool
    def flaky(x: str) -> str:
        """Transient flaky tool for retry test."""
        calls["n"] += 1
        if calls["n"] < 3:
            raise TimeoutError("temporary network timeout")
        return "recovered-ok"

    class OneToolModel(FakeModel):
        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            from langchain_core.outputs import ChatGeneration, ChatResult
            is_first_ai = not any(m.type == "tool" for m in messages)
            msg = (AIMessage(content="", tool_calls=[
                {"name": "flaky", "args": {"x": "1"}, "id": "c1"},
            ]) if is_first_ai else AIMessage(content="done: " + str(messages[-1].content)))
            return ChatResult(generations=[ChatGeneration(message=msg)])

    agent = create_agent(OneToolModel(), tools=[flaky], middleware=harness(model=OneToolModel()))
    out = agent.invoke({"messages": [("user", "run flaky")]})
    assert calls["n"] == 3
    tool_texts = [str(m.content) for m in out["messages"] if isinstance(m, ToolMessage)]
    assert any("recovered-ok" in t for t in tool_texts)