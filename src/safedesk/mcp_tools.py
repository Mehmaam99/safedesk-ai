"""Discover/load local MCP tools. One server failing never crashes the app."""
from __future__ import annotations

import asyncio
import functools
import sys
from dataclasses import dataclass

from langchain_core.tools import StructuredTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from safedesk.config import ROOT

SERVICES = {"orders": [str(ROOT / "servers" / "orders_server.py")]}


@dataclass
class ServerStatus:
    name: str
    ok: bool
    tools: list[str]
    error: str = ""


def with_sync(t: StructuredTool, server: str) -> StructuredTool:
    """MCP tools are async-only; agent also calls them sync."""
    def run(**kwargs):
        return asyncio.run(t.coroutine(**kwargs))

    return StructuredTool(
        name=t.name,
        description=t.description,
        args_schema=t.args_schema,
        func=run,
        coroutine=t.coroutine,
        response_format=t.response_format,
        metadata={**(t.metadata or {}), "mcp_server": server},
    )


@functools.cache
def load_mcp() -> tuple[tuple[StructuredTool, ...], tuple[ServerStatus, ...]]:
    tools: list[StructuredTool] = []
    report: list[ServerStatus] = []
    for name, args in SERVICES.items():
        cfg = {"transport": "stdio", "command": sys.executable, "args": args}
        try:
            found = asyncio.run(asyncio.wait_for(
                MultiServerMCPClient({name: cfg}).get_tools(), 60))
            tools += [with_sync(t, name) for t in found]
            report.append(ServerStatus(name, True, [t.name for t in found]))
        except Exception as e:  # noqa: BLE001
            report.append(ServerStatus(name, False, [],
                                       f"{type(e).__name__}: {e}"[:200]))
    return tuple(tools), tuple(report)


def mcp_tools() -> list[StructuredTool]:
    return list(load_mcp()[0])


def mcp_status() -> list[ServerStatus]:
    return list(load_mcp()[1])