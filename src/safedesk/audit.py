"""FR-09: persistent audit log for risky HITL actions (SQLite)."""
from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from safedesk.propdesk_db import init_db, list_audit_events, record_audit_event


def _json(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def log_hitl_decision(
    *,
    thread_id: str,
    actor_user_id: str,
    role: str,
    action: str,
    tool_name: str,
    args: dict | None,
    decision: str,
    edited_args: dict | None = None,
    result: Any = None,
) -> int:
    """Record an approve/edit/reject decision before/after risky action."""
    init_db()  # ensures table exists on existing DBs
    return record_audit_event(
        created_at=datetime.now(UTC).isoformat(),
        thread_id=thread_id,
        actor_user_id=actor_user_id,
        role=role,
        action=action,
        tool_name=tool_name,
        args_json=_json(args or {}) or "{}",
        edited_args_json=_json(edited_args),
        decision=decision,
        result_json=_json(result),
    )


def recent_audit(limit: int = 50) -> list[dict]:
    init_db()
    return list_audit_events(limit=limit)
