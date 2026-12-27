"""Local MCP server for mock orders/customers/tickets.
Run: uv run python servers/orders_server.py (stdio)
"""
from __future__ import annotations

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "mock_db"
mcp = FastMCP("orders")


def _load(name: str) -> list[dict]:
    return json.loads((DB / name).read_text(encoding="utf-8"))


@mcp.tool()
def find_order(order_id: str) -> dict:
    """Find an order by order ID."""
    order_id = str(order_id).strip().lstrip("#")
    for row in _load("orders.json"):
        if str(row["id"]) == order_id:
            return row
    return {"error": f"order not found: {order_id}"}


@mcp.tool()
def find_customer(name: str) -> dict:
    """Find a customer by name (partial, case-insensitive)."""
    needle = name.strip().lower()
    for row in _load("customers.json"):
        if needle in row["name"].lower():
            return row
    return {"error": f"customer not found: {name}"}


@mcp.tool()
def list_tickets(customer_id: str) -> list[dict]:
    """List support tickets for a customer ID."""
    cid = str(customer_id).strip()
    return [r for r in _load("tickets.json") if str(r["customer_id"]) == cid]


if __name__ == "__main__":
    mcp.run(transport="stdio")