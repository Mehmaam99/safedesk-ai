from langchain_core.messages import HumanMessage

from safedesk.models import get_model


def test_fake_model_returns_content() -> None:
    model = get_model("fake")
    result = model.invoke([HumanMessage(content="hello")])

    assert isinstance(result.content, str)
    assert "hello" in result.content