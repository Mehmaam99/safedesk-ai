"""FR-10 outbound connectors (dry-run default, no accidental real sends)."""
from __future__ import annotations

import json
import smtplib
from email.message import EmailMessage
from typing import Any
from urllib import request

from safedesk.config import settings


def _dry_run_result(channel: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "channel": channel, "mode": "dry_run", "sent": False, "payload": payload}


def send_whatsapp(*, to: str, body: str, dry_run: bool | None = None) -> dict[str, Any]:
    payload = {"to": to, "body": body}
    dry = settings.dry_run if dry_run is None else dry_run
    if dry or not settings.whatsapp_webhook_url:
        return _dry_run_result("whatsapp", payload)
    req = request.Request(
        settings.whatsapp_webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=15) as resp:  # noqa: S310 - URL is operator-configured
        return {"ok": True, "channel": "whatsapp", "mode": "live", "sent": True,
                "status": getattr(resp, "status", 200), "payload": payload}


def send_email(*, to: str, subject: str, body: str, dry_run: bool | None = None) -> dict[str, Any]:
    payload = {"to": to, "subject": subject, "body": body}
    dry = settings.dry_run if dry_run is None else dry_run
    if dry or not (settings.smtp_host and settings.smtp_user and settings.smtp_password):
        return _dry_run_result("email", payload)
    msg = EmailMessage()
    msg["From"] = settings.smtp_user
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        smtp.starttls()
        smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)
    return {"ok": True, "channel": "email", "mode": "live", "sent": True, "payload": payload}


def create_github_issue(*, title: str, body: str, repo: str = "", dry_run: bool | None = None) -> dict[str, Any]:
    payload = {"title": title, "body": body, "repo": repo}
    dry = settings.dry_run if dry_run is None else dry_run
    if dry or not settings.github_token or not repo:
        return _dry_run_result("github_issue", payload)
    url = f"https://api.github.com/repos/{repo}/issues"
    req = request.Request(
        url,
        data=json.dumps({"title": title, "body": body}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.github_token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=20) as resp:  # noqa: S310 - operator-configured
        raw = json.loads(resp.read().decode("utf-8"))
    return {"ok": True, "channel": "github_issue", "mode": "live", "sent": True,
            "issue_url": raw.get("html_url"), "payload": payload}