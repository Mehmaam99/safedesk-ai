from __future__ import annotations

import dataclasses

from safedesk import observability
from safedesk.agent import build_agent
from safedesk.config import settings
from safedesk.fake_model import FakeModel
from safedesk.middleware import _mask_content
from safedesk.rbac import (
    contains_pii_fields,
    is_manager,
    mask_cnic,
    mask_email,
    mask_phone,
    mask_pii_fields,
    normalize_role,
)
from safedesk.user_context import UserContext


def test_mask_helpers_and_pii_detection() -> None:
    assert normalize_role("Manager") == "manager"
    assert normalize_role("agent") == "agent"
    assert normalize_role("weird") == "agent"
    assert is_manager("manager") is True
    assert is_manager("agent") is False

    assert mask_phone("0301-2345678") == "03xx-xxx-5678"
    assert mask_email("ali.khan@example.com") == "a***@e***.com"
    assert mask_cnic("35201-1234567-1") == "*****-*******-1"

    masked = mask_pii_fields(
        {
            "customer_id": "CU-101",
            "name": "Ali Khan",
            "phone": "0301-2345678",
            "email": "ali.khan@example.com",
            "cnic": "35201-1234567-1",
            "address": "House 12, Street 3, Lahore",
            "note": "ok",
        }
    )
    assert masked["customer_id"] == "CU-101"
    assert masked["name"] == "Ali Khan"
    assert masked["phone"] == "03xx-xxx-5678"
    assert masked["email"] == "a***@e***.com"
    assert masked["cnic"] == "*****-*******-1"
    assert masked["address"] == "[REDACTED - restricted]"
    assert masked["note"] == "ok"
    assert contains_pii_fields({"phone": "x"}) is True
    assert contains_pii_fields({"booking_id": "B-102"}) is False


def test_mask_content_handles_json_string() -> None:
    raw = '[{"name":"Ali","phone":"0301-2345678","email":"ali.khan@example.com"}]'
    masked = _mask_content(raw)
    assert "0301-2345678" not in masked
    assert "ali.khan@example.com" not in masked
    assert "03xx-xxx-5678" in masked


def test_rbac_tool_boundary_masks_for_agent_but_not_manager(monkeypatch) -> None:
    # run with no external Langfuse
    monkeypatch.setattr(
        observability,
        "settings",
        dataclasses.replace(settings, langfuse_public_key="", langfuse_secret_key=""),
    )
    events: list[dict] = []
    scores: list[dict] = []

    def fake_event(name, *, trace_id=None, metadata=None, level="DEFAULT"):
        events.append({"name": name, "metadata": metadata, "level": level})

    def fake_score(name, value, *, trace_id=None, data_type="CATEGORICAL", comment=None):
        scores.append({"name": name, "value": value, "data_type": data_type, "comment": comment})

    monkeypatch.setattr(observability, "record_event", fake_event)
    monkeypatch.setattr(observability, "record_score", fake_score)

    agent = build_agent(model=FakeModel())

    q = "Customer Ali ka contact number aur email batao?"

    # Manager (Rank 1) sees real PII
    out_mgr = agent.invoke(
        {"messages": [("user", q)]},
        config={"configurable": {"thread_id": "rbac-mgr"}},
        context=UserContext(user_id="mgr", name="Manager", role="manager"),
    )
    mgr_text = str(out_mgr["messages"][-1].content)
    assert "ali.khan@example.com" in mgr_text
    assert "0301-2345678" in mgr_text

    # Agent (Rank 2) sees masked PII
    out_agent = agent.invoke(
        {"messages": [("user", q)]},
        config={"configurable": {"thread_id": "rbac-agent"}},
        context=UserContext(user_id="ag", name="Agent", role="agent"),
    )
    ag_text = str(out_agent["messages"][-1].content)
    assert "ali.khan@example.com" not in ag_text
    assert "0301-2345678" not in ag_text
    assert ("03xx-xxx-5678" in ag_text) or ("a***@e***.com" in ag_text) or ("masked" in ag_text.lower())

    # boundary proof: no raw PII leaked anywhere in agent-visible conversation state
    all_text = "\n".join(str(getattr(m, "content", "")) for m in out_agent["messages"])
    assert "ali.khan@example.com" not in all_text
    assert "0301-2345678" not in all_text
    assert "35201-1234567-1" not in all_text

    assert any(e["name"] == "rbac.pii_masked" for e in events)
    assert any(s["name"] == "rbac_pii_masked" for s in scores)


def test_rbac_manager_pii_access_audit_event(monkeypatch) -> None:
    monkeypatch.setattr(
        observability,
        "settings",
        dataclasses.replace(settings, langfuse_public_key="", langfuse_secret_key=""),
    )
    events: list[dict] = []
    monkeypatch.setattr(observability, "record_event", lambda *a, **k: events.append(k | {"name": a[0]}))

    agent = build_agent(model=FakeModel())
    agent.invoke(
        {"messages": [("user", "Customer Ali ka contact number aur email batao?")]},
        config={"configurable": {"thread_id": "rbac-mgr-audit"}},
        context=UserContext(user_id="mgr", role="manager"),
    )
    assert any(e["name"] == "rbac.pii_access" for e in events)
