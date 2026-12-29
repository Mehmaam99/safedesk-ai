"""FR-02 tests: PropDesk MCP servers, real stdio round-trips and env registry."""
from __future__ import annotations

from pathlib import Path

import pytest

from safedesk.config import ROOT
from safedesk.mcp_tools import (
    GITHUB_MCP_URL,
    build_registry,
    load_registry,
    selected_server_names,
)
from safedesk.policy_docs import list_docs, read_doc, search_docs
from safedesk.seed_propdesk import seed_db

DOCS_DIR = ROOT / "data" / "propdesk_docs"


# ---------- Pure policy docs & registry tests (fast, no subprocess) ----------

def test_policy_docs_list_read_and_search() -> None:
    docs = list_docs(DOCS_DIR)
    assert len(docs) >= 6
    assert any(d["name"] == "payment_plans.md" for d in docs)

    text = read_doc("payment_plans.md", DOCS_DIR)
    assert "4,500,000" in text

    refund_hits = search_docs("refund deduction cancellation days", docs_dir=DOCS_DIR)
    assert refund_hits and refund_hits[0]["doc_name"] == "refund_cancellation.md"

    discount_hits = search_docs("discount approval manager percent", docs_dir=DOCS_DIR)
    assert discount_hits and discount_hits[0]["doc_name"] == "discount_policy.md"

    assert search_docs("", docs_dir=DOCS_DIR) == []


@pytest.mark.parametrize("bad", [
    "../pyproject.toml",
    "..\\..\\.env",
    "/etc/passwd",
    "pyproject.toml",
    "payment_plans.md.bak",
    "",
])
def test_policy_docs_path_traversal_blocked(bad: str) -> None:
    with pytest.raises(ValueError):
        read_doc(bad, DOCS_DIR)


def test_registry_selection_and_github_gate() -> None:
    assert selected_server_names("propdesk_db, propdesk_docs") == [
        "propdesk_db", "propdesk_docs",
    ]
    assert selected_server_names("") == [
        "propdesk_db", "propdesk_docs",
    ]

    # GitHub requested but disabled / missing token -> clean disabled entry
    reg_off = build_registry(["github"], github_enabled=False, github_token="tok")
    assert "disabled_reason" in reg_off["github"]

    reg_no_tok = build_registry(["github"], github_enabled=True, github_token="")
    assert "disabled_reason" in reg_no_tok["github"]

    # GitHub enabled with token -> real streamable_http config
    reg_on = build_registry(["github"], github_enabled=True, github_token="ghp_test")
    gh = reg_on["github"]
    assert gh["transport"] == "streamable_http"
    assert gh["url"] == GITHUB_MCP_URL
    assert gh["headers"]["Authorization"] == "Bearer ghp_test"

    # Unknown server -> clean disabled reason, no exception
    reg_unknown = build_registry(["does_not_exist"])
    assert "disabled_reason" in reg_unknown["does_not_exist"]


# ---------- Real MCP stdio integration (module-scoped for speed) ----------

@pytest.fixture(scope="module")
def mcp_bundle(tmp_path_factory: pytest.TempPathFactory):
    db_file = tmp_path_factory.mktemp("mcp_db") / "propdesk.sqlite"
    seed_db(db_file)
    registry = build_registry(
        ["propdesk_db", "propdesk_docs"],
        db_path=str(db_file),
        docs_dir=str(DOCS_DIR),
    )
    tools, report = load_registry(registry)
    return db_file, {t.name: t for t in tools}, report


def test_mcp_servers_connect_and_expose_expected_tools(mcp_bundle) -> None:
    _, tools, report = mcp_bundle
    by_name = {s.name: s for s in report}
    assert by_name["propdesk_db"].ok, by_name["propdesk_db"].error
    assert by_name["propdesk_docs"].ok, by_name["propdesk_docs"].error

    expected = {
        "search_units", "get_unit_price_plan", "find_customer_by_name",
        "get_booking", "get_installments", "get_customer_bookings", "get_customer_notes",
        "list_policy_docs", "read_policy_doc", "search_policy_docs",
    }
    assert expected.issubset(tools.keys())


def test_mcp_db_tools_query_real_sqlite(mcp_bundle) -> None:
    _, tools, _ = mcp_bundle

    avail = tools["search_units"].invoke({"size_marla": 5, "status": "available"})
    assert {u["unit_id"] for u in avail} == {"FH-5M-102", "FH-5M-103", "FH-5M-106"}

    plan = tools["get_unit_price_plan"].invoke({"unit_id": "FH-5M-102"})
    assert plan["price_pkr"] == 4_500_000
    assert plan["payment_plan"]["down_payment_pkr"] == 900_000
    assert plan["payment_plan"]["installment_amount_pkr"] == 300_000
    assert plan["payment_plan"]["installment_count"] == 12

    booking = tools["get_booking"].invoke({"booking_id": "B-102"})
    assert booking["customer_name"] == "Ali Khan"
    assert booking["next_installment"]["due_date"] == "2027-01-15"
    assert booking["next_installment"]["amount_pkr"] == 300_000

    inst = tools["get_installments"].invoke({"booking_id": "B-103"})
    assert inst["next_installment"]["status"] == "overdue"

    cust = tools["find_customer_by_name"].invoke({"name": "Ali"})
    assert len(cust) == 1 and cust[0]["customer_id"] == "CU-101"

    cbooks = tools["get_customer_bookings"].invoke({"customer_id": "CU-101"})
    assert [b["booking_id"] for b in cbooks] == ["B-102"]

    cnotes = tools["get_customer_notes"].invoke({"customer_id": "CU-101"})
    assert len(cnotes) == 1 and "WhatsApp" in cnotes[0]["note"]

    missing = tools["get_booking"].invoke({"booking_id": "NOPE-99"})
    assert "error" in missing


def test_mcp_docs_tools_and_error_safety(mcp_bundle) -> None:
    _, tools, _ = mcp_bundle

    listed = tools["list_policy_docs"].invoke({})
    assert len(listed) >= 6

    read = tools["read_policy_doc"].invoke({"doc_name": "payment_plans.md"})
    assert "4,500,000" in read["content"]

    bad = tools["read_policy_doc"].invoke({"doc_name": "../.env"})
    assert "error" in bad and ".env" in bad["error"]

    hits = tools["search_policy_docs"].invoke({"query": "possession guarantee ROI"})
    assert hits and hits[0]["doc_name"] == "possession_handover_policy.md"


def test_mcp_auto_seeds_missing_db(tmp_path: Path) -> None:
    fresh_db = tmp_path / "fresh_propdesk.sqlite"
    assert not fresh_db.exists()
    registry = build_registry(["propdesk_db"], db_path=str(fresh_db), docs_dir=str(DOCS_DIR))
    tools, report = load_registry(registry)
    assert report[0].ok, report[0].error
    tmap = {t.name: t for t in tools}
    units = tmap["search_units"].invoke({"status": "available", "size_marla": 10})
    assert len(units) == 2
    assert fresh_db.exists()


def test_mcp_one_disabled_or_broken_server_does_not_break_others(tmp_path: Path) -> None:
    db_file = tmp_path / "ok.sqlite"
    seed_db(db_file)
    registry = build_registry(["propdesk_db"], db_path=str(db_file))
    registry["github"] = {"disabled_reason": "GitHub MCP disabled for test."}
    registry["broken"] = {
        "transport": "stdio",
        "command": "python_that_does_not_exist_12345.exe",
        "args": ["nope.py"],
    }
    tools, report = load_registry(registry)
    by_name = {s.name: s for s in report}
    assert by_name["propdesk_db"].ok is True
    assert by_name["github"].ok is False
    assert "disabled" in by_name["github"].error.lower()
    assert by_name["broken"].ok is False
    assert "search_units" in {t.name for t in tools}
