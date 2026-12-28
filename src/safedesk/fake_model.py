"""Offline rule-based tool-calling model (no API key)."""
from __future__ import annotations

import re
import uuid
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult


def _text(m: BaseMessage) -> str:
    c = m.content
    return c if isinstance(c, str) else " ".join(
        p.get("text", "") for p in c if isinstance(p, dict)
    )


def fake_facts(message: str) -> list[str]:
    text = re.search(r"User's message: (.*)", message, re.S)
    text = (text.group(1) if text else message).strip()
    parts = re.split(r"[.!;]\s+|\s+and\s+(?=i\b)", text, flags=re.I)
    return [p.strip().rstrip(".") for p in parts
            if re.match(r"(?i)(i|i'm|my)\b", p.strip()) and "?" not in p]


def _delegate_call(question: str, tool_name: str) -> dict[str, Any]:
    return {"name": tool_name, "args": {"question": question},
            "id": "call_" + uuid.uuid4().hex[:8]}


class FakeModel(BaseChatModel):
    tool_names: list[str] = []
    disable_streaming: bool = True

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools, **kwargs):
        names = [
            t["name"] if isinstance(t, dict)
            else getattr(t, "name", "") or getattr(t, "__name__", "")
            for t in tools
        ]
        return self.model_copy(update={"tool_names": names})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1]
        if isinstance(last, ToolMessage):
            parts = []
            for m in reversed(messages):
                if isinstance(m, ToolMessage):
                    parts.append(_text(m))
                else:
                    break
            combined = "\n".join(reversed(parts))
            return ChatResult(generations=[ChatGeneration(
                message=AIMessage(content=f"Here is what I found: {combined[:1500]}"))])

        question = next((_text(m) for m in reversed(messages)
                         if m.type == "human"), "")
        if "MemoryUpdate" in self.tool_names:
            return ChatResult(generations=[ChatGeneration(message=AIMessage(
                content="", tool_calls=[{
                    "name": "MemoryUpdate", "id": "call_" + uuid.uuid4().hex[:8],
                    "args": {"facts": fake_facts(question)}}]))])

        q = question.lower()
        cid = "call_" + uuid.uuid4().hex[:8]
        has_delegates = ("ask_policy_agent" in self.tool_names
                         or "ask_orders_agent" in self.tool_names)

        if has_delegates and "send_customer_reply" in self.tool_names and re.search(
            r"\b(send|draft)\b.*\b(reply|message|email)\b|\breply to\b", q
        ):
            return ChatResult(generations=[ChatGeneration(
                message=AIMessage(content="", tool_calls=[self._send_reply_call(question)]))])

        if has_delegates:
            calls: list[dict[str, Any]] = []
            wants_policy = bool(re.search(
                r"policy|refund|shipping|warranty|delivery|window|percent|%|fee", q))
            wants_orders = bool(re.search(
                r"order\s*#?\s*\d+|#\d+|\bstatus\b|shipped|tracking|ticket|"
                r"customer|email|phone", q))
            if wants_policy and "ask_policy_agent" in self.tool_names:
                calls.append(_delegate_call(question, "ask_policy_agent"))
            if wants_orders and "ask_orders_agent" in self.tool_names:
                calls.append(_delegate_call(question, "ask_orders_agent"))
            if calls:
                return ChatResult(generations=[ChatGeneration(
                    message=AIMessage(content="", tool_calls=calls))])

        call: dict[str, Any] | None = None
        if ("send_customer_reply" in self.tool_names
                and re.search(r"\b(send|draft)\b.*\b(reply|message|email)\b|\breply to\b", q)):
            call = self._send_reply_call(question)
        elif ("refund_calculator" in self.tool_names
                and re.search(r"\d+(?:\.\d+)?\s*%|\brestocking\b|\bpercent\b", q)):
            amount = re.search(r"[\d.]+", question)
            pct = re.search(r"(\d+(?:\.\d+)?)\s*%", question)
            call = {"name": "refund_calculator",
                    "args": {"amount": float(amount.group(0)) if amount else 100.0,
                             "percent": float(pct.group(1)) if pct else 0.0}, "id": cid}
        elif ("find_order" in self.tool_names and re.search(r"order\s*#?\s*\d+|#\d+|\bstatus\b", q)):
            m = re.search(r"#?(\d{3,})", question)
            call = {"name": "find_order", "args": {"order_id": m.group(1) if m else "1042"}, "id": cid}
        elif ("list_tickets" in self.tool_names and re.search(r"ticket", q)):
            m = re.search(r"C\d+", question, re.I)
            call = {"name": "list_tickets", "args": {"customer_id": m.group(0).upper() if m else "C101"}, "id": cid}
        elif ("find_customer" in self.tool_names and re.search(r"customer|email|phone|who is", q)):
            m = re.search(r"(?:customer|contact|for)\s+([A-Za-z]+)", question, re.I)
            call = {"name": "find_customer", "args": {"name": m.group(1) if m else "Ali"}, "id": cid}
        elif ("search_policies" in self.tool_names and re.search(r"policy|refund|shipping|warranty|delivery|escalat", q)):
            call = {"name": "search_policies", "args": {"query": question[:200]}, "id": cid}

        msg = (AIMessage(content="", tool_calls=[call]) if call
               else AIMessage(content=f"(fake model) You asked: {question[:200]}"))
        return ChatResult(generations=[ChatGeneration(message=msg)])

    @staticmethod
    def _send_reply_call(question: str) -> dict[str, Any]:
        cust = re.search(r"\b(C\d+)\b", question, re.I)
        subj = re.search(r"subject\s+(.+?)\s+body\s+", question, re.I)
        body = re.search(r"body\s+(.+)$", question, re.I)
        return {"name": "send_customer_reply", "args": {
            "customer_id": cust.group(1).upper() if cust else "C101",
            "subject": subj.group(1).strip() if subj else "Support update",
            "body": body.group(1).strip() if body else "Your request has been reviewed.",
        }, "id": "call_" + uuid.uuid4().hex[:8]}