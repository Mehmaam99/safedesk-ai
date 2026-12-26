"""Offline fake model for development/tests (no API key)."""
from __future__ import annotations

from langchain_core.messages import AIMessage


class FakeModel:
    """Tiny stand-in that echoes the last user message."""

    def invoke(self, messages, **kwargs):
        last = messages[-1] if messages else None
        content = getattr(last, "content", "")
        if not isinstance(content, str):
            content = str(content)
        return AIMessage(content=f"(fake) You said: {content}")