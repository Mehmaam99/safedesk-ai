"""LLM Gateway: single entry point for model selection, providers and fallback.

Switch providers via MODEL in .env (fake, groq:<model>, anthropic:<model>,
openai:<model>, openrouter:<org>/<model>).
FR-04 (updated): Groq models can route through local Portkey gateway when
USE_PORTKEY=true and gateway is reachable; otherwise fall back to direct ChatGroq.
`fake` always bypasses the gateway (offline CI/tests).
"""
from __future__ import annotations

from langchain.chat_models import init_chat_model

from safedesk.config import settings
from safedesk.fake_model import FakeModel
from safedesk.gateway import (
    build_gateway_chat_model_with_fallback,
    is_gateway_reachable,
)

GROQ_KNOWN_PREFIXES = ("llama", "mixtral", "gemma", "qwen", "deepseek", "whisper", "openai/gpt-oss")


def _looks_like_groq_model(name: str) -> bool:
    lower = name.lower()
    return lower.startswith("groq:") or any(lower.startswith(p) for p in GROQ_KNOWN_PREFIXES)


def get_model(model_name: str | None = None):
    name = model_name or settings.model
    if name == "fake":
        return FakeModel()
    groq_model_id = name.split(":", 1)[-1] if name.startswith("groq:") else name
    # Recognize Groq-hosted model ids structurally (not only when GROQ_API_KEY
    # is set): CI has no keys, and newer langchain init_chat_model() raises
    # ValueError on unprefixed ids like 'openai/gpt-oss-120b'.
    if name.startswith("groq:") or _looks_like_groq_model(name):
        if settings.use_portkey and is_gateway_reachable(settings.portkey_base_url):
            return build_gateway_chat_model_with_fallback(groq_model_id)
        from langchain_groq import ChatGroq
        return ChatGroq(model=groq_model_id)
    return init_chat_model(name)


def gateway_fallbacks() -> list:
    """Compatibility shim: primary->backup fallback is handled inside gateway model wrapper."""
    return []
