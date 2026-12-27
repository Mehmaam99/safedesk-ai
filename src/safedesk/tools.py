"""Local deterministic tools (no LLM, no API calls)."""
from __future__ import annotations

from langchain_core.tools import tool

from safedesk.config import ROOT

POLICIES_DIR = ROOT / "data" / "policies"


@tool
def search_policies(query: str) -> str:
    """Search policy markdown files and return top matching sections."""
    words = [w.lower() for w in query.split() if len(w) > 2]
    if not words:
        return "No matching policy found."

    hits: list[tuple[int, str]] = []
    for path in sorted(POLICIES_DIR.glob("*.md")):
        for section in path.read_text(encoding="utf-8").split("\n## "):
            title = section.splitlines()[0].strip().lstrip("# ")
            body = "\n".join(section.splitlines()[1:]).strip()
            score = sum(word in (title + " " + body).lower() for word in words)
            if score:
                hits.append((score, f"[{path.name}] {title}\n{body}"))

    if not hits:
        return "No matching policy found."
    hits.sort(key=lambda item: -item[0])
    return "\n\n---\n\n".join(text for _, text in hits[:3])


@tool
def refund_calculator(amount: float, percent: float = 0.0) -> str:
    """Compute refund after a percentage fee."""
    if amount < 0 or percent < 0 or percent > 100:
        return "Invalid input: amount >= 0 and percent between 0 and 100."
    refund = round(amount * (1 - percent / 100), 2)
    fee = round(amount - refund, 2)
    return f"Original: {amount:.2f} | Fee ({percent}%): {fee:.2f} | Refund: {refund:.2f}"