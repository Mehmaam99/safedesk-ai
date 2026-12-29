"""Observability: per-run step trace + Langfuse end-to-end tracing (FR-05).

Design rules:
- Graceful no-op when LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are absent.
- Observability NEVER breaks an agent run: score/event/flush/url helpers swallow
  client errors (log.debug only).
- Explicit `Langfuse(...)` instance is created before any CallbackHandler so
  Langfuse v5's global client registry maps `public_key` to a fully configured
  client (secret_key + base_url). In Langfuse v5, `get_client(public_key=...)`
  without a prior explicit `Langfuse(public_key=...)` returns a disabled client.
- Each `traced(...)` call uses a fresh `CallbackHandler` bound to an explicit
  `trace_id` (generated via `new_trace_id()` or passed in for HITL resume), so
  trace IDs are deterministic and safe across concurrent runs and threads.
"""
from __future__ import annotations

import functools
import json
import logging
import time

from langchain.agents.middleware import AgentMiddleware
from langfuse.langchain import CallbackHandler
from opentelemetry import trace as otel_trace

from safedesk.config import settings

log = logging.getLogger(__name__)

TRACE_ID_META_KEY = "propdesk_trace_id"
COST_DETAILS_ATTR = "langfuse.observation.cost_details"

# Groq reference list prices in USD per token (input, output), used ONLY for
# dashboard analytics. Real spend on Groq free tier is $0.00 and Langfuse Hobby
# costs $0.00 — these numbers never trigger any billing.
GROQ_REFERENCE_PRICES_USD_PER_TOKEN: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-120b": (3.3e-7, 7.1e-7),
    "openai/gpt-oss-20b": (1.7e-7, 3.6e-7),
}


def compute_cost_details(
    model: str | None, prompt_tokens: int, completion_tokens: int
) -> dict[str, float] | None:
    """Return Langfuse cost_details dict for known Groq models, else None."""
    if not model:
        return None
    key = model.removeprefix("groq/")
    prices = GROQ_REFERENCE_PRICES_USD_PER_TOKEN.get(key)
    if prices is None:
        return None
    pin, pout = prices
    in_cost = round(max(0, prompt_tokens) * pin, 10)
    out_cost = round(max(0, completion_tokens) * pout, 10)
    return {"input": in_cost, "output": out_cost, "total": round(in_cost + out_cost, 10)}


class PropDeskCallbackHandler(CallbackHandler):
    """Langfuse CallbackHandler that also reports Groq cost_details on generations.

    Langfuse's built-in price catalog has no `gpt-oss` entries and project pk/sk
    keys lack the `models:CUD` permission to create custom model prices via API.
    Setting `langfuse.observation.cost_details` on the still-open generation span
    BEFORE `super().on_llm_end()` detaches its context token and ends the span
    populates `cost_details` and `total_cost` in Langfuse with zero UI setup.
    """

    def on_llm_end(self, response, *, run_id, parent_run_id=None, **kwargs):
        try:
            llm_out = getattr(response, "llm_output", None) or {}
            model = llm_out.get("model_name")
            usage = llm_out.get("token_usage") or {}
            prompt_tokens = usage.get("prompt_tokens")
            completion_tokens = usage.get("completion_tokens")
            if prompt_tokens is None or completion_tokens is None:
                gens = getattr(response, "generations", None) or []
                last = gens[-1][-1] if gens and gens[-1] else None
                msg = getattr(last, "message", None)
                um = getattr(msg, "usage_metadata", None) or {}
                prompt_tokens = um.get("input_tokens", 0)
                completion_tokens = um.get("output_tokens", 0)
                rm = getattr(msg, "response_metadata", None) or {}
                model = model or rm.get("model_name")
            cd = compute_cost_details(
                model, int(prompt_tokens or 0), int(completion_tokens or 0)
            )
            if cd is not None:
                span = otel_trace.get_current_span()
                if span.is_recording():
                    span.set_attribute(COST_DETAILS_ATTR, json.dumps(cd))
        except Exception:  # noqa: BLE001 - observability must never break LLM runs
            log.debug("cost_details attach skipped", exc_info=True)
        super().on_llm_end(
            response, run_id=run_id, parent_run_id=parent_run_id, **kwargs
        )


def _ms(start: float) -> int:
    return round((time.perf_counter() - start) * 1000)


class Trace(AgentMiddleware):
    """Collects model and tool calls with latency and token usage."""

    def __init__(self):
        super().__init__()
        self.events: list[dict] = []
        self.langfuse_trace_id: str | None = None
        self.langfuse_trace_url: str | None = None

    def wrap_model_call(self, request, handler):
        start = time.perf_counter()
        response = handler(request)
        msg = response.result[-1]
        usage = getattr(msg, "usage_metadata", None) or {}
        self.events.append({
            "step": "model",
            "ms": _ms(start),
            "tools_called": [c["name"] for c in getattr(msg, "tool_calls", [])],
            "tokens": usage.get("total_tokens", 0),
        })
        return response

    def wrap_tool_call(self, request, handler):
        start = time.perf_counter()
        result = handler(request)
        self.events.append({
            "step": "tool:" + request.tool_call["name"],
            "ms": _ms(start),
            "args": request.tool_call["args"],
        })
        return result


def langfuse_enabled() -> bool:
    return bool(settings.langfuse_enabled)


@functools.lru_cache(maxsize=8)
def _build_client(public_key: str, secret_key: str, base_url: str):
    from langfuse import Langfuse

    # Instantiating Langfuse registers it under `public_key` in Langfuse's
    # global registry; CallbackHandler(public_key=...) then finds it.
    return Langfuse(
        public_key=public_key,
        secret_key=secret_key,
        base_url=base_url,
        timeout=10,
    )


def get_langfuse_client():
    if not langfuse_enabled():
        return None
    try:
        return _build_client(
            settings.langfuse_public_key,
            settings.langfuse_secret_key,
            settings.langfuse_base_url,
        )
    except Exception:  # noqa: BLE001 - observability must never break app runs
        log.debug("langfuse client init failed", exc_info=True)
        return None


def langfuse_handler(trace_id: str | None = None):
    if not langfuse_enabled():
        return None
    try:
        if get_langfuse_client() is None:
            return None
        return PropDeskCallbackHandler(
            public_key=settings.langfuse_public_key,
            trace_context={"trace_id": trace_id} if trace_id else None,
        )
    except Exception:  # noqa: BLE001
        log.debug("langfuse handler init failed", exc_info=True)
        return None


def new_trace_id(seed: str | None = None) -> str | None:
    """Generate a Langfuse-compatible trace id (None when Langfuse disabled)."""
    client = get_langfuse_client()
    if client is None:
        return None
    try:
        return client.create_trace_id(seed=seed)
    except Exception:  # noqa: BLE001
        log.debug("langfuse create_trace_id failed", exc_info=True)
        return None


def extract_trace_id(config: dict | None) -> str | None:
    md = (config or {}).get("metadata") or {}
    return md.get(TRACE_ID_META_KEY)


def trace_url(trace_id: str | None) -> str | None:
    """Return Langfuse UI URL for trace_id, or None on failure/disabled.

    Note: Langfuse SDK fetches project_id once via HTTP and caches it; wrapped
    in try/except so an unreachable Langfuse host never crashes the UI.
    """
    if not langfuse_enabled() or not trace_id:
        return None
    client = get_langfuse_client()
    if client is None:
        return None
    try:
        return client.get_trace_url(trace_id=trace_id)
    except Exception:  # noqa: BLE001
        log.debug("langfuse get_trace_url failed", exc_info=True)
        return None


def _merge_unique(*iterables) -> list[str]:
    out: list[str] = []
    for it in iterables:
        for item in it or []:
            s = str(item)
            if s not in out:
                out.append(s)
    return out


def traced(
    config: dict,
    *,
    user_id: str,
    thread_id: str,
    tags=(),
    trace_id: str | None = None,
    metadata: dict | None = None,
    trace_name: str | None = None,
    role: str | None = None,
) -> dict:
    """Attach Langfuse CallbackHandler + trace metadata (user/session/tags).

    Returns `config` unchanged when Langfuse keys are not configured.
    Reuse the same `trace_id` on HITL resume to keep approve/edit/reject spans
    in the same Langfuse trace.
    """
    if not langfuse_enabled():
        return config

    handler = langfuse_handler(trace_id=trace_id)
    if handler is None:
        return config

    resolved_tid = trace_id or new_trace_id()
    role_tags = [f"role:{role}"] if role else []
    all_tags = _merge_unique(config.get("tags"), tags, role_tags, ["propdesk"])

    md = {**dict(config.get("metadata") or {}), **dict(metadata or {})}
    md.update({
        "langfuse_user_id": user_id,
        "langfuse_session_id": thread_id,
        "langfuse_tags": all_tags,
    })
    if role:
        md["role"] = role
    if trace_name:
        md["langfuse_trace_name"] = trace_name
    if resolved_tid:
        md[TRACE_ID_META_KEY] = resolved_tid

    raw_callbacks = config.get("callbacks")
    callbacks = list(raw_callbacks) if isinstance(raw_callbacks, (list, tuple)) else []
    callbacks.append(handler)

    return {
        **config,
        "callbacks": callbacks,
        "tags": all_tags,
        "metadata": md,
    }


def merge_tags(config: dict, *extra_tags: str) -> dict:
    """Return a copy of `config` with extra tags in both tags and langfuse_tags."""
    md = dict(config.get("metadata") or {})
    all_tags = _merge_unique(config.get("tags"), md.get("langfuse_tags"), extra_tags)
    md["langfuse_tags"] = all_tags
    return {**config, "tags": all_tags, "metadata": md}


def _has_active_span() -> bool:
    """True only when an active, recording OTel span exists in current context."""
    try:
        span = otel_trace.get_current_span()
        return bool(
            span is not None
            and span.is_recording()
            and span.get_span_context().is_valid
        )
    except Exception:  # noqa: BLE001
        return False


def record_score(
    name: str,
    value,
    *,
    trace_id: str | None = None,
    data_type: str = "CATEGORICAL",
    comment: str | None = None,
) -> None:
    """Record a score on an explicit trace (or current span trace). Never raises.

    When `trace_id` is None and no active span exists (e.g. agent invoked without
    `traced()`), silently skip so untraced runs never log context warnings or
    drop orphan scores.
    """
    if not langfuse_enabled():
        return
    client = get_langfuse_client()
    if client is None:
        return
    try:
        if trace_id:
            client.create_score(
                name=name, value=value, trace_id=trace_id,
                data_type=data_type, comment=comment,
            )
        elif _has_active_span():
            client.score_current_trace(
                name=name, value=value, data_type=data_type, comment=comment,
            )
    except Exception:  # noqa: BLE001
        log.debug("langfuse record_score failed", exc_info=True)


def record_event(
    name: str,
    *,
    trace_id: str | None = None,
    metadata: dict | None = None,
    level: str = "DEFAULT",
) -> None:
    """Record a Langfuse event span (child of current span unless trace_id given)."""
    if not langfuse_enabled():
        return
    client = get_langfuse_client()
    if client is None:
        return
    if not trace_id and not _has_active_span():
        return
    try:
        client.create_event(
            name=name,
            trace_context={"trace_id": trace_id} if trace_id else None,
            metadata=metadata,
            level=level,
        )
    except Exception:  # noqa: BLE001
        log.debug("langfuse record_event failed", exc_info=True)


def record_hitl_decision(
    decision: str, tool_name: str = "", trace_id: str | None = None
) -> None:
    """Shared helper (UI + evals) to log human approve/edit/reject decisions."""
    comment = f"tool={tool_name}" if tool_name else None
    record_score(
        "hitl_decision", decision, trace_id=trace_id,
        data_type="CATEGORICAL", comment=comment,
    )
    record_event(
        "hitl.decision",
        trace_id=trace_id,
        metadata={"decision": decision, "tool": tool_name},
    )


def flush() -> None:
    if not langfuse_enabled():
        return
    client = get_langfuse_client()
    if client is None:
        return
    try:
        client.flush()
    except Exception:  # noqa: BLE001
        log.debug("langfuse flush failed", exc_info=True)
