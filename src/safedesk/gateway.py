"""LiteLLM Proxy gateway helpers for PropDesk AI (FR-04).

Architecture:
- LiteLLM Proxy runs as a separate local process (isolated via `uv tool run` so its
  `mcp>=2` dependency never collides with our app's `mcp<2` FastMCP requirement).
- PropDesk agents talk to the proxy with standard `ChatOpenAI(base_url=...)`; no
  `litellm` SDK import is needed inside the app process.
- `get_model()` in models.py uses this module to route Groq models through the
  gateway when reachable, and fall back to direct `ChatGroq` when it is down.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

import yaml
from langchain_openai import ChatOpenAI

from safedesk.config import ROOT, settings

DEFAULT_LITELLM_PROXY_VERSION = "1.115.1"
# LiteLLM 1.115.1's 'langfuse' proxy callback explicitly requires langfuse>=4.7,<5
# (verified at runtime: it raises ImportError on langfuse 5.x). App .venv separately
# uses langfuse 5.x for LangChain CallbackHandler — processes are isolated.
LITELLM_LANGFUSE_PKG_SPEC = "langfuse>=4.7,<5"
DEFAULT_LITELLM_CONFIG = ROOT / "litellm_config.yaml"
DEFAULT_LITELLM_HOST = "127.0.0.1"
DEFAULT_LITELLM_PORT = 4000

MODEL_ALIAS_MAP = {
    "openai/gpt-oss-20b": "primary",
    "gpt-oss-20b": "primary",
    "openai/gpt-oss-120b": "strong",
    "gpt-oss-120b": "strong",
}

_HEALTH_TTL_SECONDS = 5.0
_health_cache: dict[str, tuple[float, bool]] = {}


def litellm_model_alias(model_name: str) -> str:
    """Map a Groq model id (or groq:... string) to a litellm_config.yaml alias."""
    clean = (model_name or "").strip()
    if clean.startswith("groq:"):
        clean = clean.split(":", 1)[1]
    if clean.startswith("groq/"):
        clean = clean[len("groq/"):]
    if clean in {"primary", "strong"}:
        return clean
    return MODEL_ALIAS_MAP.get(clean.lower(), "primary")


def gateway_health_url(base_url: str | None = None) -> str:
    base = (base_url or settings.litellm_base_url).strip().rstrip("/")
    root = base[:-3] if base.endswith("/v1") else base
    return f"{root}/health/liveliness"


def is_gateway_reachable(
    base_url: str | None = None,
    timeout: float = 0.6,
    use_cache: bool = True,
) -> bool:
    """True iff LiteLLM proxy answers /health/liveliness with HTTP 200. Never raises."""
    url = gateway_health_url(base_url)
    now = time.monotonic()
    if use_cache and url in _health_cache:
        ts, ok = _health_cache[url]
        if now - ts < _HEALTH_TTL_SECONDS:
            return ok
    ok = False
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310
            ok = resp.status == 200
    except Exception:  # noqa: BLE001 - health check must never crash model setup
        ok = False
    _health_cache[url] = (now, ok)
    return ok


def build_gateway_chat_model(
    groq_model: str = "openai/gpt-oss-20b",
    base_url: str | None = None,
    api_key: str | None = None,
    timeout: float = 60.0,
    max_retries: int = 1,
) -> ChatOpenAI:
    """ChatOpenAI client pointed at the local LiteLLM Proxy OpenAI-compatible API."""
    # Newer openai SDKs reject an empty api_key even for a localhost gateway
    # (CI has no .env / LITELLM_MASTER_KEY). Use a non-secret placeholder only as
    # last resort; a real configured key always takes precedence.
    resolved_key = (
        api_key
        or settings.litellm_api_key
        or settings.litellm_master_key
        or "local-litellm-proxy-no-key"
    )
    return ChatOpenAI(
        model=litellm_model_alias(groq_model),
        base_url=base_url or settings.litellm_base_url,
        api_key=resolved_key,
        timeout=timeout,
        max_retries=max_retries,
    )


def langfuse_callback_enabled(explicit: bool | None = None) -> bool:
    """Enable Langfuse callback only when requested AND both keys are configured."""
    requested = settings.litellm_langfuse_enabled if explicit is None else explicit
    return bool(requested and settings.langfuse_enabled)


def render_litellm_config(
    config_path: str | Path | None = None,
    enable_langfuse: bool | None = None,
) -> dict[str, Any]:
    """Load litellm_config.yaml and apply env-gated Langfuse callback safely."""
    path = Path(config_path or DEFAULT_LITELLM_CONFIG)
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    litellm_settings = dict(cfg.get("litellm_settings") or {})
    if langfuse_callback_enabled(enable_langfuse):
        litellm_settings["success_callback"] = ["langfuse"]
    else:
        litellm_settings.pop("success_callback", None)
    cfg["litellm_settings"] = litellm_settings
    return cfg


def effective_config_path(
    enable_langfuse: bool | None = None,
    config_path: str | Path | None = None,
) -> Path:
    """Return config file path to pass to LiteLLM (temp YAML only if LF enabled)."""
    if not langfuse_callback_enabled(enable_langfuse):
        return Path(config_path or DEFAULT_LITELLM_CONFIG)
    cfg = render_litellm_config(config_path, enable_langfuse=True)
    out = Path(tempfile.gettempdir()) / "propdesk_litellm_config.runtime.yaml"
    out.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return out


def proxy_launch_command(
    config_path: str | Path | None = None,
    host: str = DEFAULT_LITELLM_HOST,
    port: int = DEFAULT_LITELLM_PORT,
    version: str = DEFAULT_LITELLM_PROXY_VERSION,
    with_langfuse: bool = False,
) -> list[str]:
    """Isolated `uv tool run` command so proxy deps never clash with app mcp<2."""
    cmd = ["uv", "tool", "run", "--from", f"litellm[proxy]=={version}"]
    if with_langfuse:
        cmd += ["--with", LITELLM_LANGFUSE_PKG_SPEC]
    cfg_file = Path(config_path or DEFAULT_LITELLM_CONFIG)
    cmd += [
        "litellm",
        "--config", str(cfg_file),
        "--host", host,
        "--port", str(port),
        "--num_workers", "1",
    ]
    return cmd


def proxy_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Environment for proxy subprocess (UTF-8 avoids Windows cp1252 banner crash)."""
    env = dict(base_env if base_env is not None else os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if settings.groq_api_key and not env.get("GROQ_API_KEY"):
        env["GROQ_API_KEY"] = settings.groq_api_key
    if settings.litellm_master_key and not env.get("LITELLM_MASTER_KEY"):
        env["LITELLM_MASTER_KEY"] = settings.litellm_master_key
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        env.setdefault("LANGFUSE_PUBLIC_KEY", settings.langfuse_public_key)
        env.setdefault("LANGFUSE_SECRET_KEY", settings.langfuse_secret_key)
        env.setdefault("LANGFUSE_BASE_URL", settings.langfuse_base_url)
        # LiteLLM proxy's langfuse integration reads LANGFUSE_HOST by default;
        # Langfuse SDK v5 reads LANGFUSE_BASE_URL. Export both so both agree.
        env.setdefault("LANGFUSE_HOST", settings.langfuse_base_url)
    return env


def stop_proxy_process(proc: subprocess.Popen) -> None:
    """Stop proxy and its child processes cleanly (Windows taskkill /T support)."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True, check=False,
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start local PropDesk LiteLLM Proxy")
    parser.add_argument("--host", default=DEFAULT_LITELLM_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_LITELLM_PORT)
    parser.add_argument("--version", default=DEFAULT_LITELLM_PROXY_VERSION)
    parser.add_argument(
        "--langfuse", action="store_true",
        help="Enable Langfuse callback (requires LANGFUSE_PUBLIC_KEY/SECRET in env)",
    )
    args = parser.parse_args(argv)

    enable_lf = langfuse_callback_enabled(True if args.langfuse else None)
    if args.langfuse and not enable_lf:
        print(
            "ERROR: --langfuse requested but LANGFUSE_PUBLIC_KEY or LANGFUSE_SECRET_KEY is empty.",
            file=sys.stderr,
        )
        return 2
    if not (settings.litellm_master_key or os.getenv("LITELLM_MASTER_KEY")):
        print(
            "ERROR: LITELLM_MASTER_KEY is not set in .env (LiteLLM refuses to boot without it).\n"
            "Generate one with:\n"
            '  python -c "import secrets; print(\'sk-\' + secrets.token_hex(32))"\n'
            "Add it to .env as both LITELLM_MASTER_KEY and LITELLM_API_KEY.",
            file=sys.stderr,
        )
        return 2
    cfg_path = effective_config_path(enable_langfuse=enable_lf)
    cmd = proxy_launch_command(
        config_path=cfg_path, host=args.host, port=args.port,
        version=args.version, with_langfuse=enable_lf,
    )
    print(f"Starting PropDesk LiteLLM Proxy on http://{args.host}:{args.port}/v1")
    print(f"Config: {cfg_path} | Langfuse callback: {enable_lf}")
    print("Models: primary (groq/openai/gpt-oss-20b) <-> strong (groq/openai/gpt-oss-120b)")
    print("Command:", " ".join(cmd), flush=True)

    proc = subprocess.Popen(cmd, env=proxy_env(), cwd=str(ROOT))
    try:
        return proc.wait()
    except KeyboardInterrupt:
        print("\nStopping PropDesk LiteLLM Proxy...")
        stop_proxy_process(proc)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
