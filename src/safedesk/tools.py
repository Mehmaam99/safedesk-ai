"""Local tools the agent can call."""
from __future__ import annotations

from pathlib import Path

from langchain.tools import tool

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "policies"


@tool
def search_policies(query: str) -> str:
    """Search local policy docs for a support question."""
    q = query.lower()
    hits: list[str] = []
    for path in DATA_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        if any(word in text.lower() for word in q.split()):
            hits.append(f"### {path.name}\n{text}")
    return "\n\n".join(hits[:2]) if hits else "No matching policy found."


@tool
def refund_calculator(amount: float, percent: float) -> str:
    """Calculate refund after deducting the given percent fee."""
    return f"{amount * (100 - percent) / 100:.2f}"


@tool
def send_customer_reply(customer_id: str, subject: str, body: str) -> str:
    """Draft/send a reply to a customer. RISKY: requires human approval before sending."""
    # Demo only: real system would call email/ticket API after approval.
    return f"Reply ready for {customer_id}: {subject} | {body}"