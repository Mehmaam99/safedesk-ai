"""FR-03 tests: draft-only comms tools + customer notes DB helper."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from langchain.messages import ToolMessage

from safedesk.agent import build_agent
from safedesk.comms_tools import (
    COMMS_TOOLS,
    build_escalation_summary,
    draft_customer_message,
    draft_engineering_issue,
)
from safedesk.config import ROOT
from safedesk.propdesk_db import get_customer_notes
from safedesk.seed_propdesk import seed_db
from safedesk.user_context import UserContext


def test_draft_customer_message_english_and_urdu() -> None:
    en = draft_customer_message.invoke({
        "customer_name": "Ali Khan",
        "facts": "your next installment of PKR 300,000 is due on 2027-01-15",
        "language": "en",
        "channel": "email",
    })
    assert "DRAFT ONLY - English - EMAIL - NOT SENT" in en
    assert "Ali Khan" in en and "PKR 300,000" in en and "2027-01-15" in en

    ur = draft_customer_message.invoke({
        "customer_name": "Sara",
        "facts": "PKR 425,000 installment overdue hai, due date 2026-11-10 thi",
        "language": "roman_urdu",
    })
    assert "Roman Urdu" in ur and "NOT SENT" in ur
    assert "Assalam-o-Alaikum Sara" in ur and "PKR 425,000" in ur


def test_draft_tools_never_invent_extra_numbers() -> None:
    out = draft_customer_message.invoke({
        "customer_name": "Bilal",
        "facts": "visit is scheduled",
        "language": "en",
    })
    # Only digits allowed are none here -> ensure no PKR amount got fabricated
    assert "PKR" not in out.split("NOT SENT]")[-1]


def test_build_escalation_summary_owner_and_priority() -> None:
    s = build_escalation_summary.invoke({
        "issue": "Customer disputes refund deduction",
        "customer_ref": "B-103",
        "priority": "urgent",
        "evidence": "Booking B-103 overdue PKR 425,000",
    })
    assert "ESCALATION DRAFT - FOR HUMAN REVIEW" in s
    assert "Priority: urgent" in s
    assert "Sales Manager (Rank 1)" in s
    assert "B-103" in s

    low = build_escalation_summary.invoke({"issue": "Doc clarification", "priority": "bogus"})
    assert "Priority: normal" in low and "Human Support Lead" in low


def test_draft_engineering_issue_markdown_no_side_effects(tmp_path: Path) -> None:
    db_file = tmp_path / "untouched.sqlite"
    seed_db(db_file)
    before = db_file.stat().st_mtime_ns

    out = draft_engineering_issue.invoke({
        "title": "Installment reminder latency",
        "details": "Reminder draft took longer than expected.",
        "severity": "high",
    })
    assert "ISSUE DRAFT - NOT CREATED ON GITHUB" in out
    assert "Labels: propdesk, severity:high" in out
    assert "## Summary" in out
    assert db_file.stat().st_mtime_ns == before


def test_comms_tools_only_on_comms_specialist_not_supervisor() -> None:
    names = {t.name for t in COMMS_TOOLS}
    assert names == {"draft_customer_message", "build_escalation_summary", "draft_engineering_issue"}
    agent = build_agent()
    # Drafting must never pause on HITL nor call send_customer_reply
    out = agent.invoke(
        {"messages": [("user", "Draft an email to Sara saying PKR 425,000 is overdue")]},
        config={"configurable": {"thread_id": "t-comms-only"}},
        context=UserContext(user_id="u1"),
    )
    assert "__interrupt__" not in out
    tnames = [m.name for m in out["messages"] if isinstance(m, ToolMessage)]
    assert "send_customer_reply" not in tnames
    assert names.isdisjoint(tnames)


def test_get_customer_notes_db_helper(tmp_path: Path) -> None:
    db_file = tmp_path / "notes.sqlite"
    seed_db(db_file)
    notes = get_customer_notes("cu-101", db_file)
    assert len(notes) == 1
    assert notes[0]["note_id"] == "NT-01"
    assert "WhatsApp" in notes[0]["note"]

    with sqlite3.connect(db_file) as conn:
        count = conn.execute("SELECT COUNT(*) FROM customer_notes").fetchone()[0]
    assert count >= 2
    assert get_customer_notes("CU-999", db_file) == []

    # Also present on default seeded DB
    assert isinstance(get_customer_notes("CU-101"), list)
    assert (ROOT / "data" / "propdesk.sqlite").exists()
