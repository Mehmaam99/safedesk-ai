"""Local tools the agent can call."""
from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

from langchain.tools import tool

from safedesk.connectors import send_email, send_whatsapp
from safedesk.propdesk_db import init_db, record_action_request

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
    wa = send_whatsapp(to=customer_id, body=body)
    email = send_email(to=customer_id, subject=subject, body=body)
    return (
        f"Reply ready for {customer_id}: {subject} | {body} "
        f"(whatsapp={wa['mode']}, email={email['mode']}, sent={wa['sent'] or email['sent']})"
    )


def _record(kind: str, ref_id: str, payload: dict) -> int:
    init_db()
    return record_action_request(
        created_at=datetime.now(UTC).isoformat(),
        kind=kind,
        status="approved_executed_local",
        ref_id=ref_id,
        payload_json=json.dumps(payload, ensure_ascii=False, default=str),
        actor_user_id=str(payload.get("actor_user_id", "unknown")),
        role=str(payload.get("role", "unknown")),
    )


@tool
def create_booking_hold(booking_id: str, reason: str, hold_days: int = 7) -> str:
    """Create a booking/unit hold request. RISKY: requires human approval before action."""
    payload = {"booking_id": booking_id, "reason": reason, "hold_days": hold_days}
    req_id = _record("booking_hold", booking_id, payload)
    return (
        f"Booking hold request recorded locally (request_id={req_id}, booking={booking_id}, "
        f"hold_days={hold_days}). No external system was called."
    )


@tool
def apply_discount(booking_id: str, discount_pct: float, reason: str) -> str:
    """Apply a discount/concession to a booking. RISKY: requires human approval before action."""
    payload = {"booking_id": booking_id, "discount_pct": discount_pct, "reason": reason}
    req_id = _record("discount", booking_id, payload)
    return (
        f"Discount request recorded locally (request_id={req_id}, booking={booking_id}, "
        f"discount_pct={discount_pct}). No billing/booking system was changed externally."
    )


@tool
def create_escalation_ticket(customer_ref: str, issue: str, priority: str = "normal") -> str:
    """Create an escalation/support ticket. RISKY: requires human approval before action."""
    payload = {"customer_ref": customer_ref, "issue": issue, "priority": priority}
    req_id = _record("escalation_ticket", customer_ref or "unknown", payload)
    return (
        f"Escalation ticket recorded locally (ticket_id={req_id}, ref={customer_ref}, "
        f"priority={priority}). No external ticket system was called."
    )