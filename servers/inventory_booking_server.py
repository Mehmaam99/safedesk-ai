"""FastMCP server: PropDesk inventory, bookings, installments and customers (SQLite).

Run standalone: uv run python servers/inventory_booking_server.py (stdio)
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from safedesk.propdesk_db import find_customers as db_find_customers
from safedesk.propdesk_db import get_booking as db_get_booking
from safedesk.propdesk_db import get_customer_bookings as db_get_customer_bookings
from safedesk.propdesk_db import get_customer_notes as db_get_customer_notes
from safedesk.propdesk_db import get_installments as db_list_installments
from safedesk.propdesk_db import get_unit as db_get_unit
from safedesk.propdesk_db import next_installment as db_next_installment
from safedesk.propdesk_db import resolve_db_path
from safedesk.propdesk_db import search_units as db_search_units
from safedesk.seed_propdesk import seed_db

mcp = FastMCP("propdesk_inventory_booking")

# Quarterly payment count from data/propdesk_docs/payment_plans.md
QUARTERS_PLOT_5 = 12
QUARTERS_PLOT_10 = 16
QUARTERS_APARTMENT = 10


def _quarter_count(unit: dict) -> int:
    if unit.get("category") == "apartment":
        return QUARTERS_APARTMENT
    return QUARTERS_PLOT_10 if float(unit.get("size_marla", 0)) >= 10 else QUARTERS_PLOT_5


@mcp.tool()
def search_units(
    size_marla: float | None = None,
    status: str | None = None,
    category: str | None = None,
) -> list[dict]:
    """Search units by size in marla (e.g. 5 or 10), status (available/held/sold) or category (plot/apartment)."""
    return db_search_units(size_marla=size_marla, status=status, category=category)


@mcp.tool()
def get_unit_price_plan(unit_id: str) -> dict:
    """Get exact unit price, booking amount and quarterly installment plan for a unit ID (e.g. FH-5M-102)."""
    unit = db_get_unit(unit_id.strip().upper())
    if not unit:
        return {"error": f"Unit not found: {unit_id}"}
    n = _quarter_count(unit)
    remaining = unit["price_pkr"] - unit["booking_amount_pkr"]
    pct = round(unit["booking_amount_pkr"] * 100 / unit["price_pkr"])
    return {
        **unit,
        "payment_plan": {
            "down_payment_pkr": unit["booking_amount_pkr"],
            "down_payment_pct": pct,
            "remaining_balance_pkr": remaining,
            "installment_count": n,
            "frequency": "quarterly",
            "installment_amount_pkr": remaining // n,
        },
    }


@mcp.tool()
def find_customer_by_name(name: str) -> list[dict]:
    """Find customers by first/last name (word prefix, case-insensitive) or exact customer_id (CU-101)."""
    clean = (name or "").strip()
    if clean.upper().startswith("CU-"):
        rows = db_find_customers(customer_id=clean.upper())
        return rows or db_find_customers(name=clean)
    return db_find_customers(name=clean)


@mcp.tool()
def get_booking(booking_id: str) -> dict:
    """Get booking details by booking ID (e.g. B-102) including customer name and next due installment."""
    clean = booking_id.strip().lstrip("#").upper()
    booking = db_get_booking(clean)
    if not booking:
        return {"error": f"Booking not found: {booking_id}"}
    return {**booking, "next_installment": db_next_installment(clean)}


@mcp.tool()
def get_installments(booking_id: str) -> dict:
    """List all installments for a booking ID plus the next unpaid installment (pending/overdue)."""
    clean = booking_id.strip().lstrip("#").upper()
    if not db_get_booking(clean):
        return {"error": f"Booking not found: {booking_id}"}
    return {
        "booking_id": clean,
        "installments": db_list_installments(clean),
        "next_installment": db_next_installment(clean),
    }


@mcp.tool()
def get_customer_bookings(customer_id: str) -> list[dict]:
    """List all bookings belonging to a customer_id (e.g. CU-101), newest first."""
    return db_get_customer_bookings(customer_id.strip().upper())


@mcp.tool()
def get_customer_notes(customer_id: str) -> list[dict]:
    """List saved internal notes for a customer_id (e.g. CU-101), newest first."""
    return db_get_customer_notes(customer_id.strip().upper())


if __name__ == "__main__":
    if not resolve_db_path().exists():
        seed_db()
    mcp.run(transport="stdio")
