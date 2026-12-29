"""Runtime controls around model/tool calls."""
from __future__ import annotations

import ipaddress
import socket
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