"""Simple chat loop: messages -> model -> answer (no tools yet)."""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from safedesk.models import get_model

SYSTEM = "You are PropDesk AI, a concise real-estate sales support assistant."


def reply(user_text: str, history=None, model=None) -> str:
    messages = [SystemMessage(content=SYSTEM)]
    messages += list(history or [])
    messages.append(HumanMessage(content=user_text))
    return (model or get_model()).invoke(messages).content