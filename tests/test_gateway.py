"""Offline tests for Portkey gateway wiring (no real gateway needed)."""
from __future__ import annotations

import dataclasses
import socket

import pytest
from langchain_openai import ChatOpenAI

from safedesk import gateway, models
from safedesk.config import settings
from safedesk.fake_model import FakeModel


def _unused_base_url() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}/v1"


def test_gateway_health_url():
    assert gateway.gateway_health_url("http://127.0.0.1:8787/v1") == "http://127.0.0.1:8787/health"
    assert gateway.gateway_health_url("http://127.0.0.1:8787/v1/") == "http://127.0.0.1:8787/health"


def test_is_gateway_reachable_down_port_returns_false():
    assert gateway.is_gateway_reachable(_unused_base_url(), use_cache=False) is False


def test_build_gateway_chat_model():
    m = gateway.build_gateway_chat_model(
        "groq:openai/gpt-oss-20b",
        base_url="http://127.0.0.1:8787/v1",
        api_key="local-key",
    )
    assert isinstance(m, ChatOpenAI)
    assert m.model_name == "openai/gpt-oss-20b"
    assert str(m.openai_api_base).rstrip("/") == "http://127.0.0.1:8787/v1"


def test_build_gateway_chat_model_with_fallback(monkeypatch):
    monkeypatch.setattr(
        gateway,
        "settings",
        dataclasses.replace(
            settings,
            portkey_primary_model="groq/openai/gpt-oss-20b",
            portkey_backup_model="groq/openai/gpt-oss-120b",
        ),
    )
    m = gateway.build_gateway_chat_model_with_fallback("groq:openai/gpt-oss-20b", base_url="http://127.0.0.1:8787/v1")
    primary = getattr(m, "runnable", m)
    assert isinstance(primary, ChatOpenAI)
    assert primary.model_name == "openai/gpt-oss-20b"
    assert len(getattr(m, "fallbacks", [])) == 1


def test_get_model_fake_always_bypasses_gateway(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("fake must never touch the gateway")

    monkeypatch.setattr(models, "is_gateway_reachable", boom)
    monkeypatch.setattr(models, "settings", dataclasses.replace(settings, use_portkey=True))
    assert isinstance(models.get_model("fake"), FakeModel)


def test_get_model_routes_groq_via_portkey_when_enabled_and_reachable(monkeypatch):
    monkeypatch.setattr(
        models,
        "settings",
        dataclasses.replace(settings, use_portkey=True, portkey_base_url="http://127.0.0.1:8787/v1"),
    )
    monkeypatch.setattr(models, "is_gateway_reachable", lambda *a, **k: True)
    m = models.get_model("groq:openai/gpt-oss-20b")
    primary = getattr(m, "runnable", m)
    assert isinstance(primary, ChatOpenAI)
    assert str(primary.openai_api_base).rstrip("/") == "http://127.0.0.1:8787/v1"


@pytest.mark.parametrize("use_portkey,reachable", [(True, False), (False, True)])
def test_get_model_direct_groq_fallback(monkeypatch, use_portkey, reachable):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key-not-real")
    monkeypatch.setattr(
        models,
        "settings",
        dataclasses.replace(settings, use_portkey=use_portkey, groq_api_key="test-groq-key-not-real"),
    )

    def fake_reachable(*args, **kwargs):
        if not use_portkey:
            raise AssertionError("USE_PORTKEY=false must skip health check")
        return reachable

    monkeypatch.setattr(models, "is_gateway_reachable", fake_reachable)
    from langchain_groq import ChatGroq

    m = models.get_model("groq:openai/gpt-oss-20b")
    assert isinstance(m, ChatGroq)
    assert m.model == "openai/gpt-oss-20b"
