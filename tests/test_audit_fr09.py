from __future__ import annotations

import dataclasses
import uuid

from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from safedesk.agent import RISKY_TOOLS, build_agent
from safedesk.audit import log_hitl_decision, recent_audit
from safedesk.fake_model import FakeModel
from safedesk.propdesk_db import init_db
from safedesk.user_context import UserContext


class ScriptedModel(FakeModel):
    script: list = []

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.script:
            return ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def _tc(name: str, args: dict) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": "c" + uuid.uuid4().hex[:8]}],
    )


def _patch_db(monkeypatch, tmp_path):
    from safedesk import config as cfgmod
    from safedesk import propdesk_db as dbmod

    db = tmp_path / "propdesk.sqlite"
    patched = dataclasses.replace(cfgmod.settings, propdesk_db_path=str(db))
    monkeypatch.setattr(cfgmod, "settings", patched)
    monkeypatch.setattr(dbmod, "settings", patched)
    init_db(db)
    return db


def test_risky_tools_require_hitl() -> None:
    assert set(RISKY_TOOLS) == {
        "send_customer_reply",
        "create_booking_hold",
        "apply_discount",
        "create_escalation_ticket",
    }
    for cfg in RISKY_TOOLS.values():
        assert cfg["allowed_decisions"] == ["approve", "edit", "reject"]


def test_risky_action_no_side_effect_until_approved(tmp_path, monkeypatch) -> None:
    _patch_db(monkeypatch, tmp_path)

    sm = ScriptedModel()
    agent = build_agent(model=sm, checkpointer=InMemorySaver(), store=InMemoryStore())
    thread = {"configurable": {"thread_id": "hitl-hold"}}
    ctx = UserContext(user_id="mgr1", role="manager")

    sm.script.append(_tc("create_booking_hold", {"booking_id": "B-102", "reason": "customer requested", "hold_days": 7}))
    out = agent.invoke({"messages": [("user", "Hold booking B-102 for 7 days")]}, config=thread, context=ctx)
    assert "__interrupt__" in out
    action = out["__interrupt__"][0].value["action_requests"][0]
    assert action["name"] == "create_booking_hold"
    assert not [m for m in out["messages"] if getattr(m, "name", "") == "create_booking_hold"]

    # reject -> no side effect execution
    out2 = agent.invoke(Command(resume={"decisions": [{"type": "reject", "message": "no"}]}), config=thread, context=ctx)
    assert "__interrupt__" not in out2


def test_audit_log_records_approve_edit_reject(tmp_path, monkeypatch) -> None:
    _patch_db(monkeypatch, tmp_path)

    log_hitl_decision(thread_id="t1", actor_user_id="u1", role="manager", action="send_customer_reply",
                      tool_name="send_customer_reply", args={"customer_id": "CU-101", "body": "hi"},
                      decision="approve", result={"status": "ok"})
    log_hitl_decision(thread_id="t1", actor_user_id="u1", role="manager", action="apply_discount",
                      tool_name="apply_discount", args={"booking_id": "B-102", "discount_pct": 10},
                      decision="edit", edited_args={"booking_id": "B-102", "discount_pct": 5}, result={"status": "ok"})
    log_hitl_decision(thread_id="t1", actor_user_id="u2", role="agent", action="create_escalation_ticket",
                      tool_name="create_escalation_ticket", args={"customer_ref": "CU-101", "issue": "late"},
                      decision="reject", result={"reject_reason": "not needed"})

    rows = recent_audit(limit=10)
    assert len(rows) == 3
    decisions = [r["decision"] for r in rows]
    assert "reject" in decisions and "edit" in decisions and "approve" in decisions
    edit_row = next(r for r in rows if r["decision"] == "edit")
    assert "discount_pct" in (edit_row["edited_args_json"] or "")
    assert edit_row["actor_user_id"] == "u1"