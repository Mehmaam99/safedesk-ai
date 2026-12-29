"""Offline tests for FR-04 LiteLLM Proxy gateway wiring (no proxy or API key needed)."""
from __future__ import annotations

import dataclasses
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import yaml
from langchain_openai import ChatOpenAI

from safedesk import gateway, models
from safedesk.config import ROOT, settings
from safedesk.fake_model import FakeModel


def _unused_base_url() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}/v1"


def test_litellm_model_alias_mapping():
    assert gateway.litellm_model_alias("groq:openai/gpt-oss-20b") == "primary"
    assert gateway.litellm_model_alias("openai/gpt-oss-20b") == "primary"
    assert gateway.litellm_model_alias("groq/openai/gpt-oss-120b") == "strong"
    assert gateway.litellm_model_alias("gpt-oss-120b") == "strong"
    assert gateway.litellm_model_alias("strong") == "strong"
    assert gateway.litellm_model_alias("primary") == "primary"
    assert gateway.litellm_model_alias("unknown-model") == "primary"


def test_gateway_health_url_strips_v1():
    assert (
        gateway.gateway_health_url("http://127.0.0.1:4000/v1")
        == "http://127.0.0.1:4000/health/liveliness"
    )
    assert (
        gateway.gateway_health_url("http://127.0.0.1:4000/v1/")
        == "http://127.0.0.1:4000/health/liveliness"
    )


def test_is_gateway_reachable_true_false_and_cache(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        hits = 0

        def do_GET(self):
            Handler.hits += 1
            if self.path == "/health/liveliness":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'"I\'m alive!"')
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{srv.server_port}/v1"
    try:
        assert gateway.is_gateway_reachable(base_url, use_cache=True) is True
        assert gateway.is_gateway_reachable(base_url, use_cache=True) is True
        assert Handler.hits == 1  # second call served from 5s cache
        assert gateway.is_gateway_reachable(base_url, use_cache=False) is True
        assert Handler.hits == 2
    finally:
        srv.shutdown()
        srv.server_close()

    # Server stopped -> False, never raises
    assert gateway.is_gateway_reachable(base_url, use_cache=False) is False


def test_is_gateway_reachable_down_port_returns_false():
    assert gateway.is_gateway_reachable(_unused_base_url(), use_cache=False) is False


def test_build_gateway_chat_model():
    m = gateway.build_gateway_chat_model(
        "groq:openai/gpt-oss-20b",
        base_url="http://127.0.0.1:4123/v1",
        api_key="sk-test",
    )
    assert isinstance(m, ChatOpenAI)
    assert m.model_name == "primary"
    assert str(m.openai_api_base).rstrip("/") == "http://127.0.0.1:4123/v1"


def test_build_gateway_chat_model_without_master_key_ci(monkeypatch):
    """CI has no .env/LITELLM_MASTER_KEY; newer openai SDK rejects empty api_key."""
    monkeypatch.setattr(
        gateway,
        "settings",
        dataclasses.replace(settings, litellm_api_key="", litellm_master_key=""),
    )
    m = gateway.build_gateway_chat_model("groq:openai/gpt-oss-20b")
    assert isinstance(m, ChatOpenAI)
    assert m.model_name == "primary"
    assert m.openai_api_key and m.openai_api_key != ""


def test_get_model_fake_always_bypasses_gateway(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("fake must never touch the gateway")

    monkeypatch.setattr(models, "is_gateway_reachable", boom)
    monkeypatch.setattr(
        models, "settings", dataclasses.replace(settings, use_litellm=True)
    )
    assert isinstance(models.get_model("fake"), FakeModel)


def test_get_model_routes_groq_via_gateway_when_enabled_and_reachable(monkeypatch):
    monkeypatch.setattr(
        models,
        "settings",
        dataclasses.replace(settings, use_litellm=True, litellm_base_url="http://127.0.0.1:4000/v1"),
    )
    monkeypatch.setattr(gateway, "settings", models.settings)
    monkeypatch.setattr(models, "is_gateway_reachable", lambda *a, **k: True)
    m = models.get_model("groq:openai/gpt-oss-20b")
    assert isinstance(m, ChatOpenAI)
    assert m.model_name == "primary"

    m2 = models.get_model("openai/gpt-oss-120b")
    assert isinstance(m2, ChatOpenAI)
    assert m2.model_name == "strong"


def test_get_model_groq_id_without_api_key_env_ci(monkeypatch):
    """CI has no GROQ_API_KEY but Groq-hosted ids must not hit init_chat_model."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(
        models,
        "settings",
        dataclasses.replace(settings, use_litellm=True, groq_api_key=""),
    )
    monkeypatch.setattr(models, "is_gateway_reachable", lambda *a, **k: True)
    m = models.get_model("openai/gpt-oss-120b")
    assert isinstance(m, ChatOpenAI)
    assert m.model_name == "strong"


@pytest.mark.parametrize("use_litellm,reachable", [(True, False), (False, True)])
def test_get_model_direct_groq_fallback(monkeypatch, use_litellm, reachable):
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key-not-real")
    monkeypatch.setattr(
        models,
        "settings",
        dataclasses.replace(settings, use_litellm=use_litellm, groq_api_key="test-groq-key-not-real"),
    )

    def fake_reachable(*args, **kwargs):
        if not use_litellm:
            raise AssertionError("USE_LITELLM=false must skip health check")
        return reachable

    monkeypatch.setattr(models, "is_gateway_reachable", fake_reachable)
    from langchain_groq import ChatGroq

    m = models.get_model("groq:openai/gpt-oss-20b")
    assert isinstance(m, ChatGroq)
    assert m.model == "openai/gpt-oss-20b"


def test_litellm_config_yaml_router_and_secrets():
    raw = yaml.safe_load((ROOT / "litellm_config.yaml").read_text(encoding="utf-8"))
    models_by_name = {m["model_name"]: m["litellm_params"] for m in raw["model_list"]}
    assert models_by_name["primary"]["model"] == "groq/openai/gpt-oss-20b"
    assert models_by_name["strong"]["model"] == "groq/openai/gpt-oss-120b"
    for params in models_by_name.values():
        assert params["api_key"] == "os.environ/GROQ_API_KEY"

    router = raw["router_settings"]
    fb = {k: v for entry in router["fallbacks"] for k, v in entry.items()}
    assert fb["primary"] == ["strong"]
    assert fb["strong"] == ["primary"]
    assert router["cooldown_time"] > 0
    assert "num_retries" in router
    assert raw["general_settings"]["master_key"] == "os.environ/LITELLM_MASTER_KEY"
    assert raw["litellm_settings"]["drop_params"] is True
    assert "success_callback" not in raw["litellm_settings"]


def test_render_litellm_config_langfuse_env_gated(monkeypatch):
    no_keys = dataclasses.replace(
        settings, langfuse_public_key="", langfuse_secret_key="", litellm_langfuse_enabled=True
    )
    monkeypatch.setattr(gateway, "settings", no_keys)
    assert "success_callback" not in gateway.render_litellm_config()["litellm_settings"]
    assert gateway.effective_config_path() == gateway.DEFAULT_LITELLM_CONFIG

    with_keys_off = dataclasses.replace(
        settings,
        langfuse_public_key="pk-test",
        langfuse_secret_key="sk-test",
        litellm_langfuse_enabled=False,
    )
    monkeypatch.setattr(gateway, "settings", with_keys_off)
    assert gateway.langfuse_callback_enabled() is False
    assert gateway.langfuse_callback_enabled(True) is True
    assert "success_callback" not in gateway.render_litellm_config()["litellm_settings"]
    assert "success_callback" not in gateway.render_litellm_config(enable_langfuse=False)["litellm_settings"]

    on_cfg = gateway.render_litellm_config(enable_langfuse=True)
    assert on_cfg["litellm_settings"]["success_callback"] == ["langfuse"]
    runtime_path = gateway.effective_config_path(enable_langfuse=True)
    try:
        assert runtime_path != gateway.DEFAULT_LITELLM_CONFIG
        loaded = yaml.safe_load(runtime_path.read_text(encoding="utf-8"))
        assert loaded["litellm_settings"]["success_callback"] == ["langfuse"]
    finally:
        runtime_path.unlink(missing_ok=True)


def test_proxy_launch_command_isolated_uv_tool_run():
    cmd = gateway.proxy_launch_command(port=4010)
    assert cmd[:5] == ["uv", "tool", "run", "--from", f"litellm[proxy]=={gateway.DEFAULT_LITELLM_PROXY_VERSION}"]
    assert "litellm" in cmd
    assert "--host" in cmd and "127.0.0.1" in cmd
    assert "4010" in cmd
    assert "--with" not in cmd

    lf_cmd = gateway.proxy_launch_command(with_langfuse=True)
    assert "--with" in lf_cmd and gateway.LITELLM_LANGFUSE_PKG_SPEC in lf_cmd
    # LiteLLM 1.115.1 rejects langfuse 5.x in its callback (must stay <5)
    assert gateway.LITELLM_LANGFUSE_PKG_SPEC == "langfuse>=4.7,<5"


def test_proxy_env_sets_utf8_and_master_key(monkeypatch):
    monkeypatch.setattr(
        gateway,
        "settings",
        dataclasses.replace(
            settings, groq_api_key="gsk_from_settings", litellm_master_key="sk-master-from-settings"
        ),
    )
    env = gateway.proxy_env({"GROQ_API_KEY": "gsk_existing"})
    assert env["PYTHONUTF8"] == "1"
    assert env["PYTHONIOENCODING"] == "utf-8"
    assert env["GROQ_API_KEY"] == "gsk_existing"
    assert env["LITELLM_MASTER_KEY"] == "sk-master-from-settings"


def test_gateway_fallbacks_middleware(monkeypatch):
    monkeypatch.setattr(models, "get_model", lambda name: FakeModel())
    monkeypatch.setattr(
        models, "settings", dataclasses.replace(settings, model="m1", backup_model="m2")
    )
    assert len(models.gateway_fallbacks()) == 1

    monkeypatch.setattr(
        models, "settings", dataclasses.replace(settings, model="m1", backup_model="")
    )
    assert models.gateway_fallbacks() == []
