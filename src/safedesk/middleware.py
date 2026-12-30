"""Runtime controls around model/tool calls."""
from __future__ import annotations

import ipaddress
import socket
from typing import Any
from urllib.parse import urlparse

from langchain.agents.middleware import (
    ClearToolUsesEdit,
    ContextEditingMiddleware,
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    PIIMiddleware,
    SummarizationMiddleware,
    ToolCallLimitMiddleware,
    ToolErrorMiddleware,
    ToolRetryMiddleware,
    wrap_tool_call,
)
from langchain.messages import ToolMessage

from safedesk.config import settings
from safedesk.rbac import contains_pii_fields, is_manager, mask_pii_fields, role_label

TRANSIENT = (ConnectionError, TimeoutError)


def tool_error_message(exc, request):
    return f"{request.tool_call['name']} failed: {exc}. Fix the input."


def is_private_url(url: str) -> bool:
    host = urlparse(url).hostname or ""
    try:
        infos = socket.getaddrinfo(host, None)
    except (OSError, UnicodeError):
        return True
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            return True
    return False


@wrap_tool_call
def guard_tools(request, handler):
    call = request.tool_call
    if call["name"] == "fetch" and is_private_url(str(call["args"].get("url", ""))):
        return ToolMessage(
            content="Blocked by policy: internal addresses can't be fetched.",
            tool_call_id=call["id"],
        )
    return handler(request)


def _mask_content(content):
    """Mask PII fields inside tool output content (dict/list/JSON-string/str)."""
    import json as _json

    if isinstance(content, (dict, list)):
        return mask_pii_fields(content)
    if isinstance(content, str):
        s = content.strip()
        if s[:1] in ("{", "["):
            try:
                parsed = _json.loads(s)
            except Exception:  # noqa: BLE001
                return content
            if contains_pii_fields(parsed):
                masked = mask_pii_fields(parsed)
                return _json.dumps(masked, ensure_ascii=False)
        return content
    return content


@wrap_tool_call
def enforce_rbac(request, handler):
    """FR-07: code-enforced PII masking at tool boundary (never prompt-only)."""
    result = handler(request)
    try:
        ctx = getattr(request.runtime, "context", None)
        role = getattr(ctx, "role", "manager") if ctx is not None else "manager"
        tool_name = request.tool_call.get("name", "")
        if is_manager(role):
            _audit_pii_access_if_present(role, tool_name, result)
            return result
        # Agent (Rank 2): mask PII in tool outputs before model sees them.
        if isinstance(result, ToolMessage):
            content = result.content
            if contains_pii_fields(content) or (
                isinstance(content, str) and contains_pii_fields(_maybe_json(content))
            ):
                masked = _mask_content(content)
                artifact = getattr(result, "artifact", None)
                if artifact is not None and contains_pii_fields(artifact):
                    artifact = mask_pii_fields(artifact)
                result = ToolMessage(
                    content=masked,
                    tool_call_id=result.tool_call_id,
                    name=getattr(result, "name", None),
                    status=getattr(result, "status", "success"),
                    artifact=artifact,
                    metadata=getattr(result, "metadata", None),
                )
                _audit_pii_mask(role, tool_name)
        elif isinstance(result, (dict, list)) and contains_pii_fields(result):
            _audit_pii_mask(role, tool_name)
            return mask_pii_fields(result)
    except Exception:  # noqa: BLE001
        # fail closed for agent masking: if masking errors, hide raw content
        ctx = getattr(getattr(request, "runtime", None), "context", None)
        role = getattr(ctx, "role", "manager") if ctx is not None else "manager"
        if not is_manager(role):
            return ToolMessage(
                content="[REDACTED - PII masking error]",
                tool_call_id=request.tool_call.get("id"),
                name=request.tool_call.get("name"),
                status="error",
            )
    return result


def _maybe_json(content: str):
    import json as _json

    s = (content or "").strip()
    if s[:1] in ("{", "["):
        try:
            return _json.loads(s)
        except Exception:  # noqa: BLE001
            return content
    return content


def _audit_pii_mask(role: str, tool_name: str) -> None:
    try:
        from safedesk.observability import record_event, record_score

        record_event(
            "rbac.pii_masked",
            metadata={"role": role, "role_label": role_label(role), "tool": tool_name},
            level="WARNING",
        )
        record_score("rbac_pii_masked", "masked", data_type="CATEGORICAL",
                     comment=f"{role_label(role)} viewed masked PII via {tool_name}")
    except Exception:  # noqa: BLE001
        return


def _audit_pii_access_if_present(role: str, tool_name: str, result: Any) -> None:
    try:
        content = result.content if isinstance(result, ToolMessage) else result
        present = contains_pii_fields(content) or (
            isinstance(content, str) and contains_pii_fields(_maybe_json(content))
        )
        if not present:
            return
        from safedesk.observability import record_event

        record_event(
            "rbac.pii_access",
            metadata={"role": role, "role_label": role_label(role), "tool": tool_name},
            level="DEFAULT",
        )
    except Exception:  # noqa: BLE001
        return


def harness(cfg=None, model=None):
    cfg = cfg or settings
    layers = [
        PIIMiddleware("credit_card", strategy="redact"),
        ModelCallLimitMiddleware(run_limit=cfg.max_model_calls),
        ToolCallLimitMiddleware(run_limit=cfg.max_tool_calls),
        # Groq free tier can hit 429 RPM; back off enough for "try again in ~6s".
        ModelRetryMiddleware(max_retries=4, initial_delay=2.0, backoff_factor=2.0,
                             max_delay=20.0),
        ToolErrorMiddleware(tool_error_message),
        ToolRetryMiddleware(max_retries=2, initial_delay=0.2, retry_on=TRANSIENT,
                            on_failure="error"),
        guard_tools,
        enforce_rbac,
        ContextEditingMiddleware(edits=[ClearToolUsesEdit(trigger=20_000, keep=3)]),
    ]
    if model is not None:
        layers.append(
            SummarizationMiddleware(
                model,
                trigger=("messages", cfg.summarize_after),
                keep=("messages", cfg.keep_messages),
            )
        )
    return layers