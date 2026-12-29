"""MCP tool loading with env-driven registry and graceful per-server fallback.

One server failing (or being disabled/unconfigured) never crashes the app.
"""
from __future__ import annotations

import asyncio
import functools
import json
import sys
from dataclasses import dataclass

from langchain_core.tools import StructuredTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from safedesk.config import ROOT, settings

GITHUB_MCP_URL = "https://api.githubcopilot.com/mcp/"
DEFAULT_MCP_SERVERS = "propdesk_db,propdesk_docs,orders"

KNOWN_STDIO_SCRIPTS = {
    "propdesk_db": ROOT / "servers" / "inventory_booking_server.py",
    "propdesk_docs": ROOT / "servers" / "docs_server.py",
    "orders": ROOT / "servers" / "orders_server.py",
}


@dataclass
class ServerStatus:
    name: str
    ok: bool
    tools: list[str]
    error: str = ""


def selected_server_names(raw: str | None = None) -> list[str]:
    value = settings.mcp_servers if raw is None else raw
    names = [part.strip() for part in (value or "").split(",") if part.strip()]
    return names or selected_server_names(DEFAULT_MCP_SERVERS)


def build_registry(
    names: list[str] | None = None,
    *,
    db_path: str | None = None,
    docs_dir: str | None = None,
    github_enabled: bool | None = None,
    github_token: str | None = None,
) -> dict[str, dict]:
    """Build MCP connection configs for requested server names (pure, no network)."""
    names = selected_server_names() if names is None else names
    g_on = settings.github_mcp_enabled if github_enabled is None else github_enabled
    g_tok = settings.github_token if github_token is None else github_token
    registry: dict[str, dict] = {}

    for name in names:
        if name in KNOWN_STDIO_SCRIPTS:
            env: dict[str, str] = {}
            if name == "propdesk_db":
                env["PROPDESK_DB_PATH"] = str(db_path or settings.propdesk_db_path)
            elif name == "propdesk_docs":
                env["PROPDESK_DOCS_DIR"] = str(docs_dir or settings.propdesk_docs_dir)
            cfg: dict = {
                "transport": "stdio",
                "command": sys.executable,
                "args": [str(KNOWN_STDIO_SCRIPTS[name])],
            }
            if env:
                cfg["env"] = env
            registry[name] = cfg
        elif name == "github":
            if g_on and g_tok:
                registry[name] = {
                    "transport": "streamable_http",
                    "url": GITHUB_MCP_URL,
                    "headers": {"Authorization": f"Bearer {g_tok}"},
                }
            else:
                registry[name] = {"disabled_reason": (
                    "GitHub MCP disabled. Set GITHUB_MCP_ENABLED=true and GITHUB_TOKEN in .env."
                )}
        else:
            registry[name] = {"disabled_reason": (
                f"Unknown MCP server '{name}'. Known: {sorted([*KNOWN_STDIO_SCRIPTS, 'github'])}"
            )}
    return registry


def extract_mcp_payload(result):
    """Convert langchain-mcp-adapters output into clean Python dict/list/str."""
    content = result
    if isinstance(result, tuple) and len(result) == 2:
        content, artifact = result
        if isinstance(artifact, dict) and isinstance(
            artifact.get("structured_content"), dict
        ):
            sc = artifact["structured_content"]
            return sc["result"] if set(sc) == {"result"} else sc

    if not isinstance(content, list):
        return content
    texts = [b.get("text", "") for b in content
             if isinstance(b, dict) and b.get("type") == "text"]
    if not texts:
        return content
    parsed = []
    for t in texts:
        try:
            parsed.append(json.loads(t))
        except (json.JSONDecodeError, TypeError):
            parsed.append(t)
    return parsed[0] if len(parsed) == 1 else parsed


def with_sync(t: StructuredTool, server: str) -> StructuredTool:
    """Make an MCP tool return clean payloads in both sync and async calls."""
    raw_coroutine = t.coroutine
    if raw_coroutine is None:
        raise ValueError(f"MCP tool {t.name} has no coroutine")

    def run(**kwargs):
        return extract_mcp_payload(asyncio.run(raw_coroutine(**kwargs)))

    async def arun(**kwargs):
        return extract_mcp_payload(await raw_coroutine(**kwargs))

    return StructuredTool(
        name=t.name,
        description=t.description,
        args_schema=t.args_schema,
        func=run,
        coroutine=arun,
        response_format="content",
        metadata={**(t.metadata or {}), "mcp_server": server},
    )


async def _fetch_server_tools(name: str, cfg: dict) -> list[StructuredTool]:
    client = MultiServerMCPClient({name: cfg})
    found = await asyncio.wait_for(client.get_tools(), 60)
    return list(found)


def load_registry(registry: dict[str, dict]) -> tuple[tuple[StructuredTool, ...], tuple[ServerStatus, ...]]:
    """Connect to each configured server independently; collect tools and status."""
    tools: list[StructuredTool] = []
    report: list[ServerStatus] = []
    for name, cfg in registry.items():
        if "disabled_reason" in cfg:
            report.append(ServerStatus(name, False, [], cfg["disabled_reason"]))
            continue
        try:
            found = asyncio.run(_fetch_server_tools(name, cfg))
            tools += [with_sync(t, name) for t in found]
            report.append(ServerStatus(name, True, [t.name for t in found]))
        except Exception as e:  # noqa: BLE001
            report.append(ServerStatus(name, False, [],
                                       f"{type(e).__name__}: {e}"[:200]))
    return tuple(tools), tuple(report)


@functools.cache
def _cached_default() -> tuple[tuple[StructuredTool, ...], tuple[ServerStatus, ...]]:
    return load_registry(build_registry())


def load_mcp() -> tuple[tuple[StructuredTool, ...], tuple[ServerStatus, ...]]:
    return _cached_default()


def mcp_tools() -> list[StructuredTool]:
    return list(load_mcp()[0])


def mcp_status() -> list[ServerStatus]:
    return list(load_mcp()[1])


def mcp_tools_for(server_names: list[str]) -> list[StructuredTool]:
    """Return loaded MCP tools belonging to the given MCP server names."""
    wanted = set(server_names)
    return [t for t in mcp_tools() if (t.metadata or {}).get("mcp_server") in wanted]
