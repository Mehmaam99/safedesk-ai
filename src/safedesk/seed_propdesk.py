"""Deterministic seed data and loader for PropDesk SQLite demo database."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from safedesk.propdesk_db import SCHEMA_SQL, resolve_db_path

PROJECTS = [
    ("PRJ-01", "Falcon Heights", "PrimeBuild Developers", "Falcon City, Lahore", "active"),
]

UNITS = [
    # unit_id, project_id, block, category, size_label, size_marla, floor, price, booking, status
    ("FH-5M-101", "PRJ-01", "A", "plot", "5 Marla", 5.0, None, 4_500_000, 900_000, "sold"),
    ("FH-5M-102", "PRJ-01", "A", "plot", "5 Marla", 5.0, None, 4_500_000, 900_000, "available"),
    ("FH-5M-103", "PRJ-01", "A", "plot", "5 Marla", 5.0, None, 4_500_000, 900_000, "available"),
    ("FH-5M-104", "PRJ-01", "B", "plot", "5 Marla", 5.0, None, 4_600_000, 920_000, "held"),
    ("FH-5M-105", "PRJ-01", "B", "plot", "5 Marla", 5.0, None, 4_600_000, 920_000, "sold"),
    ("FH-5M-106", "PRJ-01", "B", "plot", "5 Marla", 5.0, None, 4_600_000, 920_000, "available"),
    ("FH-10M-201", "PRJ-01", "C", "plot", "10 Marla", 10.0, None, 8_500_000, 1_700_000, "sold"),
    ("FH-10M-202", "PRJ-01", "C", "plot", "10 Marla", 10.0, None, 8_500_000, 1_700_000, "available"),
    ("FH-10M-203", "PRJ-01", "C", "plot", "10 Marla", 10.0, None, 8_800_000, 1_760_000, "available"),
    ("FH-1B-301", "PRJ-01", "D", "apartment", "1 Bed", 3.0, "3rd", 6_000_000, 1_500_000, "available"),
    ("FH-1B-302", "PRJ-01", "D", "apartment", "1 Bed", 3.0, "3rd", 6_000_000, 1_500_000, "available"),
]

CUSTOMERS = [
    ("CU-101", "Ali Khan", "0301-2345678", "ali.khan@example.com", "35202-1234567-1", "House 12, Gulberg, Lahore", "ur"),
    ("CU-102", "Sara Ahmed", "0322-3456789", "sara.ahmed@example.com", "42101-2345678-2", "Flat 4B, Clifton, Karachi", "en"),
    ("CU-103", "Hamza Raza", "0333-4567890", "hamza.raza@example.com", "37401-3456789-3", "House 8, F-10, Islamabad", "ur"),
    ("CU-104", "Ayesha Malik", "0345-5678901", "ayesha.malik@example.com", "35201-4567890-4", "House 55, DHA Phase 5, Lahore", "en"),
    ("CU-105", "Bilal Hussain", "0300-6789012", "bilal.h@example.com", "36302-5678901-5", "House 21, Model Town, Lahore", "ur"),
]

BOOKINGS = [
    # booking_id, customer_id, unit_id, booking_date, total_price, discount_pct, status, sales_agent
    ("B-102", "CU-101", "FH-5M-101", "2026-07-15", 4_500_000, 0.0, "active", "agent-01"),
    ("B-103", "CU-102", "FH-10M-201", "2026-05-10", 8_500_000, 2.0, "active", "agent-02"),
    ("B-104", "CU-103", "FH-5M-104", "2026-12-26", 4_600_000, 0.0, "hold", "agent-01"),
    ("B-105", "CU-104", "FH-5M-105", "2025-02-01", 4_600_000, 0.0, "completed", "agent-03"),
]

INSTALLMENTS = [
    # installment_id, booking_id, sequence, due_date, amount, status, paid_date
    ("INS-1001", "B-102", 1, "2026-10-15", 300_000, "paid", "2026-10-12"),
    ("INS-1002", "B-102", 2, "2027-01-15", 300_000, "pending", None),
    ("INS-1003", "B-102", 3, "2027-04-15", 300_000, "pending", None),
    ("INS-1004", "B-102", 4, "2027-07-15", 300_000, "pending", None),
    ("INS-2001", "B-103", 1, "2026-08-10", 425_000, "paid", "2026-08-09"),
    ("INS-2002", "B-103", 2, "2026-11-10", 425_000, "overdue", None),
    ("INS-2003", "B-103", 3, "2027-02-10", 425_000, "pending", None),
    ("INS-3001", "B-104", 1, "2027-01-05", 255_000, "pending", None),
]

NOTES = [
    ("NT-01", "CU-101", "Prefers WhatsApp updates in Urdu. Interested in upgrading to 10 Marla later.", "agent-01", "2026-12-01T10:00:00"),
    ("NT-02", "CU-102", "Requested payment plan PDF for 10 Marla block C.", "agent-02", "2026-12-15T14:30:00"),
]


def seed_db(db_path: str | Path | None = None, reset: bool = True) -> dict[str, int]:
    path = resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        if reset:
            conn.executescript(
                "DROP TABLE IF EXISTS customer_notes;"
                "DROP TABLE IF EXISTS installments;"
                "DROP TABLE IF EXISTS bookings;"
                "DROP TABLE IF EXISTS units;"
                "DROP TABLE IF EXISTS customers;"
                "DROP TABLE IF EXISTS projects;"
            )
        conn.executescript(SCHEMA_SQL)
        conn.executemany("INSERT INTO projects VALUES (?,?,?,?,?)", PROJECTS)
        conn.executemany("INSERT INTO units VALUES (?,?,?,?,?,?,?,?,?,?)", UNITS)
        conn.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?,?)", CUSTOMERS)
        conn.executemany("INSERT INTO bookings VALUES (?,?,?,?,?,?,?,?)", BOOKINGS)
        conn.executemany("INSERT INTO installments VALUES (?,?,?,?,?,?,?)", INSTALLMENTS)
        conn.executemany("INSERT INTO customer_notes VALUES (?,?,?,?,?)", NOTES)
        conn.commit()
        counts = {}
        for table in ("projects", "units", "customers", "bookings", "installments", "customer_notes"):
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return counts
    finally:
        conn.close()

