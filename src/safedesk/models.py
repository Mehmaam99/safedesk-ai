"""LLM Gateway: single entry point for model selection, providers and fallback.

Switch providers via MODEL in .env (fake, anthropic:<model>, openai:<model>,
openrouter:<org>/<model>). Optional BACKUP_MODEL adds fallback on model errors.
"""
from __future__ import annotations

from langchain.chat_models import init_chat_model

from safedesk.config import settings
from safedesk.fake_model import FakeModel


def get_model(model_name: str | None = None):
    name = model_name or settings.model
    if name == "fake":
        return FakeModel()
    return init_chat_model(name)


def gateway_fallbacks() -> list:
    """Middleware for fallback models (empty unless BACKUP_MODEL is set)."""
    from langchain.agents.middleware import ModelFallbackMiddleware

    cfg = settings
    if cfg.backup_model and cfg.backup_model != cfg.model:
        return [ModelFallbackMiddleware(get_model(cfg.backup_model))]
    return []