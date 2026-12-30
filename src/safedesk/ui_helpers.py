"""Small UI helpers (Streamlit-free, testable)."""
from __future__ import annotations

GUARD_BANNERS = {
    "can't help with that request": ("blocked", "Guardrail blocked this request."),
    "needs a human agent": ("escalated", "Guardrail escalated this request to a human."),
    "can't share that answer": ("withheld", "Output guard withheld a potentially unsafe answer."),
    "can't make that promise": ("blocked", "Policy guard blocked an unauthorized promise."),
}


def guardrail_banner(text: str) -> tuple[str, str] | None:
    low = (text or "").lower()
    for needle, banner in GUARD_BANNERS.items():
        if needle in low:
            return banner
    return None


def cost_chip(trace_total_cost: float | None = None) -> str:
    # Real billing is $0 on Groq free tier + Langfuse Hobby. This is only an estimate.
    if trace_total_cost is None:
        return "Estimated LLM cost: $0.00 (Groq free tier / Langfuse Hobby) — dashboard estimate, not a bill"
    return f"Estimated LLM cost: ${trace_total_cost:.6f} (dashboard estimate, not a bill; Groq/Langfuse free tier = $0.00)"


def source_lines(events: list[str]) -> list[str]:
    out = []
    seen = set()
    for e in events:
        s = str(e)
        if "tool" not in s.lower() and "ask_" not in s.lower():
            continue
        if s in seen:
            continue
        seen.add(s)
        out.append(s)
    return out[-8:]