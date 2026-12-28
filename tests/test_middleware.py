from langchain.agents.middleware import (
    ContextEditingMiddleware,
    ModelCallLimitMiddleware,
    PIIMiddleware,
    SummarizationMiddleware,
    ToolErrorMiddleware,
)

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