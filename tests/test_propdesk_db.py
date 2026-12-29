"""FR-01 tests: PropDesk SQLite data layer and policy docs consistency."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from safedesk.config import ROOT
from safedesk.propdesk_db import (
    connect,
    find_customers,
    get_booking,
    get_customer,
    get_customer_bookings,
    get_installments,
    get_unit,
    next_installment,
    search_units,
)
from safedesk.seed_propdesk import seed_db

DOCS_DIR = ROOT / "data" / "propdesk_docs"


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "propdesk.sqlite"
    seed_db(path)
    return path


def test_seed_counts_and_idempotent_reseed(tmp_path: Path) -> None:
    path = tmp_path / "propdesk.sqlite"
    first = seed_db(path)
    second = seed_db(path)
    assert first == second
    assert first["projects"] == 1
    assert first["units"] == 11
    assert first["customers"] == 5
    assert first["bookings"] == 4
    assert first["installments"] == 8
    assert first["customer_notes"] == 2


def test_search_available_5_marla_units(db: Path) -> None:
    units = search_units(size_marla=5, status="available", db_path=db)
    ids = {u["unit_id"] for u in units}
    assert ids == {"FH-5M-102", "FH-5M-103", "FH-5M-106"}
    prices = {u["price_pkr"] for u in units}
    assert prices == {4_500_000, 4_600_000}
    assert all(u["project_name"] == "Falcon Heights" for u in units)


def test_search_units_filters_category_and_sold_excluded(db: Path) -> None:
    apts = search_units(category="apartment", status="available", db_path=db)
    assert len(apts) == 2
    assert all(a["price_pkr"] == 6_000_000 for a in apts)
    # Sold unit FH-5M-101 must not appear in available search
    assert get_unit("FH-5M-101", db_path=db)["status"] == "sold"
    assert get_unit("NOPE-1", db_path=db) is None


def test_booking_lookup_and_customer_bookings(db: Path) -> None:
    b = get_booking("B-102", db_path=db)
    assert b is not None
    assert b["customer_id"] == "CU-101"
    assert b["customer_name"] == "Ali Khan"
    assert b["total_price_pkr"] == 4_500_000
    assert b["status"] == "active"
    assert get_booking("B-999", db_path=db) is None

    bookings = get_customer_bookings("CU-101", db_path=db)
    assert [x["booking_id"] for x in bookings] == ["B-102"]


def test_next_installment_rules(db: Path) -> None:
    nxt = next_installment("B-102", db_path=db)
    assert nxt is not None
    assert nxt["sequence"] == 2
    assert nxt["due_date"] == "2027-01-15"
    assert nxt["amount_pkr"] == 300_000
    assert nxt["status"] == "pending"

    # B-103 has an overdue installment earlier than pending ones -> overdue wins
    overdue_next = next_installment("B-103", db_path=db)
    assert overdue_next is not None
    assert overdue_next["status"] == "overdue"
    assert overdue_next["due_date"] == "2026-11-10"

    inst = get_installments("B-102", db_path=db)
    assert [i["sequence"] for i in inst] == [1, 2, 3, 4]
    # Completed booking B-105 has no pending/overdue installments
    assert next_installment("B-105", db_path=db) is None


def test_find_customers_by_name_id_and_phone(db: Path) -> None:
    by_name = find_customers(name="ali", db_path=db)
    assert len(by_name) == 1
    assert by_name[0]["email"] == "ali.khan@example.com"

    by_phone = find_customers(phone="0301 234 5678", db_path=db)
    assert len(by_phone) == 1
    assert by_phone[0]["customer_id"] == "CU-101"

    cust = get_customer("CU-102", db_path=db)
    assert cust is not None
    assert cust["name"] == "Sara Ahmed"
    assert get_customer("CU-999", db_path=db) is None


def test_foreign_keys_enforced(db: Path) -> None:
    with connect(db) as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO installments VALUES (?,?,?,?,?,?,?)",
            ("INS-X", "B-MISSING", 1, "2027-01-01", 1000, "pending", None),
        )


def test_policy_docs_exist_and_match_prices() -> None:
    expected = {
        "payment_plans.md",
        "refund_cancellation.md",
        "booking_hold_sop.md",
        "discount_policy.md",
        "possession_handover_policy.md",
        "customer_data_access.md",
    }
    actual = {p.name for p in DOCS_DIR.glob("*.md")}
    assert expected.issubset(actual)

    plans = (DOCS_DIR / "payment_plans.md").read_text(encoding="utf-8")
    assert "4,500,000" in plans and "900,000" in plans and "300,000" in plans
    assert "8,500,000" in plans and "425,000" in plans
    assert "6,000,000" in plans and "450,000" in plans

    access = (DOCS_DIR / "customer_data_access.md").read_text(encoding="utf-8")
    assert "Rank 1" in access and "Rank 2" in access and "masked" in access
