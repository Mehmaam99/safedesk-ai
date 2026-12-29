"""LLM Gateway: single entry point for model selection, providers and fallback.

Switch providers via MODEL in .env (fake, groq:<model>, anthropic:<model>,
openai:<model>, openrouter:<org>/<model>). Optional BACKUP_MODEL adds fallback.
"""
from __future__ import annotations

import os

from langchain.chat_models import init_chat_model

from safedesk.config import settings
from safedesk.fake_model import FakeModel

GROQ_KNOWN_PREFIXES = ("llama", "mixtral", "gemma", "qwen", "deepseek", "whisper", "openai/gpt-oss")


def _looks_like_groq_model(name: str) -> bool:
    lower = name.lower()
    return lower.startswith("groq:") or any(lower.startswith(p) for p in GROQ_KNOWN_PREFIXES)


def get_model(model_name: str | None = None):
    name = model_name or settings.model
    if name == "fake":
        return FakeModel()
    if name.startswith("groq:"):
        from langchain_groq import ChatGroq

        return ChatGroq(model=name.split(":", 1)[1])
    if os.getenv("GROQ_API_KEY") and _looks_like_groq_model(name):
        from langchain_groq import ChatGroq

        return ChatGroq(model=name)
    return init_chat_model(name)


def gateway_fallbacks() -> list:
    """Middleware for fallback models (empty unless BACKUP_MODEL is set)."""
    from langchain.agents.middleware import ModelFallbackMiddleware

    cfg = settings
    if cfg.backup_model and cfg.backup_model != cfg.model:
        return [ModelFallbackMiddleware(get_model(cfg.backup_model))]
    return []