"""PropDesk domain data layer: SQLite schema, connections and read helpers.

All helpers return plain dicts (JSON-serializable) so MCP servers in FR-02 can
wrap them directly without custom serialization.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from safedesk.config import ROOT, settings

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS projects (
    project_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    developer TEXT NOT NULL,
    location TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS units (
    unit_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(project_id),
    block TEXT NOT NULL,
    category TEXT NOT NULL,
    size_label TEXT NOT NULL,
    size_marla REAL NOT NULL,
    floor TEXT,
    price_pkr INTEGER NOT NULL,
    booking_amount_pkr INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('available', 'held', 'sold'))
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT NOT NULL,
    cnic TEXT NOT NULL,
    address TEXT NOT NULL,
    preferred_language TEXT NOT NULL DEFAULT 'en'
);

CREATE TABLE IF NOT EXISTS bookings (
    booking_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    unit_id TEXT NOT NULL REFERENCES units(unit_id),
    booking_date TEXT NOT NULL,
    total_price_pkr INTEGER NOT NULL,
    discount_pct REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('active', 'hold', 'completed', 'cancelled')),
    sales_agent TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS installments (
    installment_id TEXT PRIMARY KEY,
    booking_id TEXT NOT NULL REFERENCES bookings(booking_id),
    sequence INTEGER NOT NULL,
    due_date TEXT NOT NULL,
    amount_pkr INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('paid', 'pending', 'overdue')),
    paid_date TEXT
);

CREATE TABLE IF NOT EXISTS customer_notes (
    note_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    note TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_units_project_size
    ON units(project_id, size_marla, status);
CREATE INDEX IF NOT EXISTS idx_bookings_customer
    ON bookings(customer_id);
CREATE INDEX IF NOT EXISTS idx_installments_booking_due
    ON installments(booking_id, due_date);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    actor_user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    action TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    args_json TEXT NOT NULL,
    edited_args_json TEXT,
    decision TEXT NOT NULL,
    result_json TEXT
);

CREATE TABLE IF NOT EXISTS action_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    ref_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    actor_user_id TEXT NOT NULL,
    role TEXT NOT NULL
);
"""


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    raw = Path(db_path) if db_path is not None else Path(settings.propdesk_db_path)
    return raw if raw.is_absolute() else ROOT / raw


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str | Path | None = None) -> Path:
    path = resolve_db_path(db_path)
    with connect(path) as conn:
        conn.executescript(SCHEMA_SQL)
    return path


def _rows(cur: sqlite3.Cursor) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def search_units(
    *,
    size_marla: float | None = None,
    status: str | None = None,
    category: str | None = None,
    project_id: str | None = None,
    db_path: str | Path | None = None,
) -> list[dict]:
    sql = (
        "SELECT u.*, p.name AS project_name, p.developer, p.location "
        "FROM units u JOIN projects p ON p.project_id = u.project_id WHERE 1=1"
    )
    params: list = []
    if size_marla is not None:
        sql += " AND u.size_marla = ?"
        params.append(size_marla)
    if status is not None:
        sql += " AND u.status = ?"
        params.append(status.lower())
    if category is not None:
        sql += " AND u.category = ?"
        params.append(category.lower())
    if project_id is not None:
        sql += " AND u.project_id = ?"
        params.append(project_id)
    sql += " ORDER BY u.price_pkr, u.unit_id"
    with connect(db_path) as conn:
        return _rows(conn.execute(sql, params))


def get_unit(unit_id: str, db_path: str | Path | None = None) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT u.*, p.name AS project_name, p.developer, p.location "
            "FROM units u JOIN projects p ON p.project_id = u.project_id "
            "WHERE u.unit_id = ?",
            (unit_id,),
        ).fetchone()
    return dict(row) if row else None


def find_customers(
    *,
    name: str | None = None,
    customer_id: str | None = None,
    phone: str | None = None,
    db_path: str | Path | None = None,
) -> list[dict]:
    sql = "SELECT * FROM customers WHERE 1=1"
    params: list = []
    if customer_id is not None:
        sql += " AND customer_id = ?"
        params.append(customer_id)
    if name is not None:
        cleaned = name.strip()
        sql += " AND (name LIKE ? OR name LIKE ?)"
        params.extend([f"{cleaned}%", f"% {cleaned}%"])
    if phone is not None:
        digits = "".join(ch for ch in phone if ch.isdigit())
        sql += " AND REPLACE(phone, '-', '') LIKE ?"
        params.append(f"%{digits}%")
    sql += " ORDER BY customer_id"
    with connect(db_path) as conn:
        return _rows(conn.execute(sql, params))


def get_customer(customer_id: str, db_path: str | Path | None = None) -> dict | None:
    rows = find_customers(customer_id=customer_id, db_path=db_path)
    return rows[0] if rows else None


def get_booking(booking_id: str, db_path: str | Path | None = None) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT b.*, c.name AS customer_name, u.size_label, u.block, u.category, "
            "p.name AS project_name FROM bookings b "
            "JOIN customers c ON c.customer_id = b.customer_id "
            "JOIN units u ON u.unit_id = b.unit_id "
            "JOIN projects p ON p.project_id = u.project_id "
            "WHERE b.booking_id = ?",
            (booking_id,),
        ).fetchone()
    return dict(row) if row else None


def get_customer_bookings(
    customer_id: str, db_path: str | Path | None = None
) -> list[dict]:
    with connect(db_path) as conn:
        return _rows(conn.execute(
            "SELECT b.*, u.size_label, u.block, u.category, p.name AS project_name "
            "FROM bookings b "
            "JOIN units u ON u.unit_id = b.unit_id "
            "JOIN projects p ON p.project_id = u.project_id "
            "WHERE b.customer_id = ? ORDER BY b.booking_date DESC, b.booking_id",
            (customer_id,),
        ))


def get_installments(
    booking_id: str, db_path: str | Path | None = None
) -> list[dict]:
    with connect(db_path) as conn:
        return _rows(conn.execute(
            "SELECT * FROM installments WHERE booking_id = ? "
            "ORDER BY sequence ASC",
            (booking_id,),
        ))


def next_installment(
    booking_id: str, db_path: str | Path | None = None
) -> dict | None:
    """Earliest unpaid installment (pending or overdue), or None if all paid."""
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM installments WHERE booking_id = ? "
            "AND status IN ('pending', 'overdue') ORDER BY due_date ASC LIMIT 1",
            (booking_id,),
        ).fetchone()
    return dict(row) if row else None


def get_customer_notes(
    customer_id: str, db_path: str | Path | None = None
) -> list[dict]:
    with connect(db_path) as conn:
        return _rows(conn.execute(
            "SELECT * FROM customer_notes WHERE customer_id = ? "
            "ORDER BY created_at DESC, note_id",
            (customer_id.strip().upper(),),
        ))

def record_audit_event(
    *,
    created_at: str,
    thread_id: str,
    actor_user_id: str,
    role: str,
    action: str,
    tool_name: str,
    args_json: str,
    decision: str,
    edited_args_json: str | None = None,
    result_json: str | None = None,
    db_path: str | Path | None = None,
) -> int:
    with connect(db_path) as conn:
        cur = conn.execute(
            """INSERT INTO audit_log
            (created_at, thread_id, actor_user_id, role, action, tool_name, args_json, edited_args_json, decision, result_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (created_at, thread_id, actor_user_id, role, action, tool_name, args_json, edited_args_json, decision, result_json),
        )
        return int(cur.lastrowid)


def list_audit_events(limit: int = 50, db_path: str | Path | None = None) -> list[dict]:
    with connect(db_path) as conn:
        return _rows(conn.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ))


def record_action_request(
    *,
    created_at: str,
    kind: str,
    status: str,
    ref_id: str,
    payload_json: str,
    actor_user_id: str,
    role: str,
    db_path: str | Path | None = None,
) -> int:
    with connect(db_path) as conn:
        cur = conn.execute(
            """INSERT INTO action_requests
            (created_at, kind, status, ref_id, payload_json, actor_user_id, role)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (created_at, kind, status, ref_id, payload_json, actor_user_id, role),
        )
        return int(cur.lastrowid)
