"""Portkey local LLM gateway helpers (FR-04 replacement).

App talks to a local/self-hosted Portkey-compatible OpenAI endpoint.
If gateway is down, models.py falls back to direct Groq.
MODEL=fake always bypasses gateway.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from langchain_openai import ChatOpenAI

from safedesk.config import settings

DEFAULT_PORTKEY_BASE_URL = "http://127.0.0.1:8787/v1"
_HEALTH_TTL_SECONDS = 5.0
_health_cache: dict[str, tuple[float, bool]] = {}


def gateway_base_url(base_url: str | None = None) -> str:
    return (base_url or settings.portkey_base_url or DEFAULT_PORTKEY_BASE_URL).strip().rstrip("/")


def gateway_health_url(base_url: str | None = None) -> str:
    base = gateway_base_url(base_url)
    root = base[:-3] if base.endswith("/v1") else base
    return f"{root}/health"


def is_gateway_reachable(
    base_url: str | None = None,
    timeout_seconds: float = 1.5,
    use_cache: bool = True,
) -> bool:
    url = gateway_health_url(base_url)
    now = time.monotonic()
    if use_cache:
        cached = _health_cache.get(url)
        if cached and (now - cached[0]) < _HEALTH_TTL_SECONDS:
            return cached[1]
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:  # noqa: S310 - local URL
            ok = 200 <= resp.status < 500
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        ok = False
    _health_cache[url] = (now, ok)
    return ok


def normalize_model_name(model_name: str) -> str:
    clean = (model_name or "").strip()
    if clean.startswith("groq:"):
        clean = clean.split(":", 1)[1]
    if clean.startswith("groq/"):
        clean = clean[len("groq/"):]
    return clean or settings.portkey_primary_model


def build_gateway_chat_model(
    groq_model: str,
    base_url: str | None = None,
    api_key: str | None = None,
    timeout: float = 30.0,
    max_retries: int = 1,
):
    """OpenAI-compatible client pointed at local Portkey gateway."""
    resolved_key = api_key or settings.portkey_api_key or os.getenv("PORTKEY_API_KEY") or "local-portkey-no-key"
    return ChatOpenAI(
        model=normalize_model_name(groq_model),
        base_url=gateway_base_url(base_url),
        api_key=resolved_key,
        timeout=timeout,
        max_retries=max_retries,
    )


def build_gateway_chat_model_with_fallback(
    groq_model: str,
    base_url: str | None = None,
    api_key: str | None = None,
):
    """Primary model with app-side backup fallback (simple crash/failover)."""
    primary = normalize_model_name(groq_model)
    backup = settings.portkey_backup_model
    model = build_gateway_chat_model(primary, base_url=base_url, api_key=api_key)
    if backup and normalize_model_name(backup) != primary:
        model = model.with_fallbacks([build_gateway_chat_model(backup, base_url=base_url, api_key=api_key)])
    return model


def gateway_fallbacks() -> list:
    """Compatibility shim; fallback is handled by build_gateway_chat_model_with_fallback."""
    return []


def render_gateway_info() -> dict:
    return {
        "gateway": "portkey",
        "base_url": gateway_base_url(),
        "primary_model": settings.portkey_primary_model,
        "backup_model": settings.portkey_backup_model,
    }


def save_gateway_info(path: str | Path) -> Path:
    p = Path(path)
    p.write_text(json.dumps(render_gateway_info(), indent=2), encoding="utf-8")
    return p
