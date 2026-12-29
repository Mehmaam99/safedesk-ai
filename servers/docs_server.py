"""FastMCP server: PropDesk policy and SOP documents (filesystem docs).

Run standalone: uv run python servers/docs_server.py (stdio)
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from safedesk.policy_docs import list_docs, read_doc, search_docs

mcp = FastMCP("propdesk_docs")


@mcp.tool()
def list_policy_docs() -> list[dict]:
    """List available policy/SOP documents (payment plans, refund, hold SOP, discount, possession, access)."""
    return list_docs()


@mcp.tool()
def read_policy_doc(doc_name: str) -> dict:
    """Read full text of a policy document by filename (e.g. payment_plans.md)."""
    try:
        return {"doc_name": doc_name, "content": read_doc(doc_name)}
    except ValueError as exc:
        return {"error": str(exc)}


@mcp.tool()
def search_policy_docs(query: str, max_results: int = 4) -> list[dict]:
    """Search policy/SOP sections by keywords and return ranked excerpts with source doc name."""
    return search_docs(query, max_results=max_results)


if __name__ == "__main__":
    mcp.run(transport="stdio")
