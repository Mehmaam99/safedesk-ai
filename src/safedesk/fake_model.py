"""Offline rule-based tool-calling model (no API key)."""
from __future__ import annotations

import re
import uuid
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult


def _text(m: BaseMessage) -> str:
    c = m.content
    return c if isinstance(c, str) else " ".join(
        p.get("text", "") for p in c if isinstance(p, dict)
    )


class FakeModel(BaseChatModel):
    tool_names: list[str] = []
    disable_streaming: bool = True

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools, **kwargs):
        names = [
            t["name"] if isinstance(t, dict)
            else getattr(t, "name", "") or getattr(t, "__name__", "")
            for t in tools
        ]
        return self.model_copy(update={"tool_names": names})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1]
        if isinstance(last, ToolMessage):
            msg = AIMessage(content=f"Here is what I found: {_text(last)[:600]}")
            return ChatResult(generations=[ChatGeneration(message=msg)])

        question = next((_text(m) for m in reversed(messages)
                         if m.type == "human"), "")
        q = question.lower()
        call: dict[str, Any] | None = None

        if ("refund_calculator" in self.tool_names
                and re.search(r"\d+.*%|refund.*\d+|\d+.*refund", q)):
            amount = re.search(r"[\d.]+", question)
            pct = re.search(r"(\d+(?:\.\d+)?)\s*%", question)
            call = {
                "name": "refund_calculator",
                "args": {
                    "amount": float(amount.group(0)) if amount else 100.0,
                    "percent": float(pct.group(1)) if pct else 0.0,
                },
                "id": "call_" + uuid.uuid4().hex[:8],
            }
        elif ("search_policies" in self.tool_names
                and re.search(r"policy|refund|shipping|warranty|delivery|escalat", q)):
            call = {
                "name": "search_policies",
                "args": {"query": question[:200]},
                "id": "call_" + uuid.uuid4().hex[:8],
            }

        msg = (AIMessage(content="", tool_calls=[call]) if call
               else AIMessage(content=f"(fake model) You asked: {question[:200]}"))
        return ChatResult(generations=[ChatGeneration(message=msg)])