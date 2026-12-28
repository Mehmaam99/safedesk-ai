"""Local tools the agent can call."""
from __future__ import annotations

import re
from pathlib import Path

from langchain.tools import tool

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "policies"

STOPWORDS = {
    "what", "is", "the", "and", "or", "of", "for", "to", "in", "on", "a", "an",
    "me", "my", "i", "can", "do", "does", "with", "about", "please", "tell",
}


@tool
def search_policies(query: str) -> str:
    """Search local policy docs, ranked by matched query terms (deterministic)."""
    terms = {t for t in re.findall(r"[a-z0-9]+", query.lower()) if t not in STOPWORDS}
    ranked: list[tuple[int, str, str]] = []
    for path in sorted(DATA_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        words = set(re.findall(r"[a-z0-9]+", text.lower()))
        score = len(terms & words)
        if score:
            ranked.append((-score, path.name, f"### {path.name}\n{text}"))
    ranked.sort()
    return "\n\n".join(text for _, _, text in ranked[:2]) if ranked else "No matching policy found."


@tool
def refund_calculator(amount: float, percent: float) -> str:
    """Calculate refund after deducting the given percent fee."""
    return f"{amount * (100 - percent) / 100:.2f}"


@tool
def send_customer_reply(customer_id: str, subject: str, body: str) -> str:
    """Draft/send a reply to a customer. RISKY: requires human approval before sending."""
    # Demo only: real system would call email/ticket API after approval.
    return f"Reply ready for {customer_id}: {subject} | {body}"