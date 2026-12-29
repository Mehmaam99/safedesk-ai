"""LLM Gateway: single entry point for model selection, providers and fallback.

Switch providers via MODEL in .env (fake, groq:<model>, anthropic:<model>,
openai:<model>, openrouter:<org>/<model>).
FR-04: Groq models route through local LiteLLM Proxy when USE_LITELLM=true and the
proxy is reachable; otherwise automatically fall back to direct ChatGroq.
`fake` always bypasses the gateway (offline CI/tests).
"""
from __future__ import annotations

from langchain.chat_models import init_chat_model

from safedesk.config import settings
from safedesk.fake_model import FakeModel
from safedesk.gateway import build_gateway_chat_model, is_gateway_reachable

GROQ_KNOWN_PREFIXES = ("llama", "mixtral", "gemma", "qwen", "deepseek", "whisper", "openai/gpt-oss")


def _looks_like_groq_model(name: str) -> bool:
    lower = name.lower()
    return lower.startswith("groq:") or any(lower.startswith(p) for p in GROQ_KNOWN_PREFIXES)


def get_model(model_name: str | None = None):
    name = model_name or settings.model
    if name == "fake":
        return FakeModel()
    # Recognize Groq-hosted model ids structurally (not only when GROQ_API_KEY
    # is set): CI has no keys, and newer langchain init_chat_model() raises
    # ValueError on unprefixed ids like 'openai/gpt-oss-120b'.
    if name.startswith("groq:") or _looks_like_groq_model(name):
        from langchain_groq import ChatGroq

        groq_model_id = name.split(":", 1)[1] if name.startswith("groq:") else name
        if settings.use_litellm and is_gateway_reachable(settings.litellm_base_url):
            return build_gateway_chat_model(groq_model_id)
        return ChatGroq(model=groq_model_id)
    return init_chat_model(name)


def gateway_fallbacks() -> list:
    """Middleware for fallback models (empty unless BACKUP_MODEL is set).

    With LiteLLM Proxy enabled, primary<->strong fallbacks run inside the proxy
    router itself (`router_settings.fallbacks` in litellm_config.yaml).
    """
    from langchain.agents.middleware import ModelFallbackMiddleware

    cfg = settings
    if cfg.backup_model and cfg.backup_model != cfg.model:
        return [ModelFallbackMiddleware(get_model(cfg.backup_model))]
    return []
