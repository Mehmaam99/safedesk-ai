from __future__ import annotations

import dataclasses

from safedesk import connectors
from safedesk.config import settings


def test_whatsapp_dry_run_default_no_network(monkeypatch) -> None:
    monkeypatch.setattr(connectors, "settings", dataclasses.replace(settings, dry_run=True, whatsapp_webhook_url="https://example.invalid"))
    r = connectors.send_whatsapp(to="CU-101", body="hello")
    assert r["ok"] is True
    assert r["mode"] == "dry_run"
    assert r["sent"] is False
    assert r["payload"]["to"] == "CU-101"


def test_email_dry_run_without_creds(monkeypatch) -> None:
    monkeypatch.setattr(connectors, "settings", dataclasses.replace(settings, dry_run=False, smtp_host="", smtp_user="", smtp_password=""))
    r = connectors.send_email(to="a@example.com", subject="Hi", body="Body")
    assert r["mode"] == "dry_run"
    assert r["sent"] is False


def test_github_issue_dry_run_without_token(monkeypatch) -> None:
    monkeypatch.setattr(connectors, "settings", dataclasses.replace(settings, dry_run=False, github_token=""))
    r = connectors.create_github_issue(title="Bug", body="details", repo="me/repo")
    assert r["mode"] == "dry_run"
    assert r["sent"] is False
