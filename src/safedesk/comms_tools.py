"""Draft-only communication and escalation tools for comms_escalation_agent.

Safety boundary:
- These tools NEVER send messages, NEVER create tickets/issues and NEVER touch the DB.
- They format verified facts supplied by the supervisor into clean drafts for staff.
- Sending (send_customer_reply) stays on the supervisor behind HITL approval.
"""
from __future__ import annotations

import re

from langchain.tools import tool

ROMAN_URDU_HINTS = (
    "urdu", "roman urdu", "roman-urdu", "urdu me", "urdu mein", "roman_urdu",
)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


@tool
def draft_customer_message(
    customer_name: str,
    facts: str,
    language: str = "en",
    channel: str = "whatsapp",
) -> str:
    """Draft (do NOT send) a customer message using only the verified facts given.

    language: 'en' for English, 'ur' / 'roman_urdu' for Roman Urdu (common on WhatsApp).
    channel: whatsapp, sms or email label for the header only.
    """
    name = _clean(customer_name) or "Customer"
    body_facts = _clean(facts).rstrip(".")
    lang = (language or "en").strip().lower()
    ch = (channel or "whatsapp").strip().lower()

    if lang in {"ur", "urdu", "roman_urdu", "roman-urdu"} or any(
        h in lang for h in ROMAN_URDU_HINTS
    ):
        text = (
            f"Assalam-o-Alaikum {name} sahib, aap ki maloomat ke liye bata rahe hain ke "
            f"{body_facts}. Agar koi aur sawal ho to please isi chat par jawab de dein. "
            "Shukriya, Falcon Heights Sales Support."
        )
        lang_label = "Roman Urdu"
    else:
        text = (
            f"Dear {name}, we would like to share the following verified update: "
            f"{body_facts}. Please reply to this message if you have any questions. "
            "Best regards, Falcon Heights Sales Support."
        )
        lang_label = "English"

    return (
        f"[DRAFT ONLY - {lang_label} - {ch.upper()} - NOT SENT]\n"
        f"To: {name}\n"
        f"{text}"
    )


@tool
def build_escalation_summary(
    issue: str,
    customer_ref: str = "",
    priority: str = "normal",
    evidence: str = "",
) -> str:
    """Build a structured escalation summary for a human support lead / manager."""
    prio = _clean(priority).lower() or "normal"
    if prio not in {"low", "normal", "medium", "high", "urgent"}:
        prio = "normal"
    owner = "Sales Manager (Rank 1)" if prio in {"high", "urgent"} else "Human Support Lead"
    ref_line = _clean(customer_ref) or "Not specified"
    ev_lines = _clean(evidence) or "See staff message context; verify in DB before replying."
    return (
        f"[ESCALATION DRAFT - FOR HUMAN REVIEW]\n"
        f"Priority: {prio}\n"
        f"Owner: {owner}\n"
        f"Customer/Ref: {ref_line}\n"
        f"Issue: {_clean(issue) or 'Unspecified issue'}\n"
        f"Verified Evidence / Context: {ev_lines}\n"
        "Recommended Next Step: Human reviewer to verify booking/installment records in "
        "PropDesk DB, then approve any customer communication before it is sent."
    )


@tool
def draft_engineering_issue(
    title: str,
    details: str,
    severity: str = "medium",
) -> str:
    """Draft (do NOT create on GitHub) an engineering/ops issue report in Markdown."""
    sev = _clean(severity).lower() or "medium"
    if sev not in {"low", "medium", "high", "critical"}:
        sev = "medium"
    labels = f"propdesk, severity:{sev}"
    return (
        "[ISSUE DRAFT - NOT CREATED ON GITHUB]\n"
        f"Title: {_clean(title) or 'PropDesk issue'}\n"
        f"Severity: {sev}\n"
        f"Labels: {labels}\n\n"
        "## Summary\n"
        f"{_clean(details) or 'Details to be added by reviewer.'}\n\n"
        "## Evidence / Context\n"
        "Provided by internal staff via PropDesk copilot; verify against logs/traces "
        "before filing."
    )


COMMS_TOOLS = [draft_customer_message, build_escalation_summary, draft_engineering_issue]
