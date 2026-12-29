"""Offline rule-based tool-calling model for PropDesk AI (no API key required).

Used in CI, tests, evals and offline demos (`MODEL=fake`). It emulates tool-calling
patterns (parallel delegation, multi-hop MCP lookups, clean summaries) without any
network calls. Real LLM runs use Groq via models.py.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

DELEGATE_INV = "ask_inventory_policy_agent"
DELEGATE_BOOK = "ask_booking_customer_agent"
DELEGATE_COMMS = "ask_comms_escalation_agent"
DELEGATES = {DELEGATE_INV, DELEGATE_BOOK, DELEGATE_COMMS}

KNOWN_NAMES = [
    "Ali Khan", "Sara Ahmed", "Hamza Raza", "Ayesha Malik", "Bilal Hussain",
    "Ali", "Sara", "Hamza", "Ayesha", "Bilal",
]
NAME_STOPWORDS = {
    "the", "a", "an", "who", "with", "details", "contact", "phone", "email", "cnic",
    "number", "id", "booking", "installment", "ki", "ka", "ke", "and", "or",
}

POLICY_RE = re.compile(
    r"policy|policies|sop|refund|cancel|cancellation|deduction|penalty|discount|"
    r"concession|possession|handover|\broi\b|guarantee|ballot|allocation|"
    r"payment plan|down payment|hold duration|hold window|hold period|"
    r"how long.*hold|days.*hold|transfer fee",
    re.I,
)
BOOK_SIGNAL_RE = re.compile(
    r"installment|instalment|due date|\bdue\b|overdue|cnic|phone|email|contact|"
    r"\bcustomer\b|buyer|client|\bnotes?\b|\bb-\d+\b|\bcu-\d+\b|"
    r"\b(?:ali|sara|hamza|ayesha|bilal)\b",
    re.I,
)
UNIT_SEARCH_RE = re.compile(r"marla|plot|apartment|\d\s*bed|available|availability|inventory", re.I)
SEND_RE = re.compile(
    r"\bsend\b.*\b(reply|message|whatsapp|email|sms)\b|\bsend reply\b|\breply to\b.*\bbody\b",
    re.I,
)
COMMS_RE = re.compile(
    r"\bdraft\b|\bdrafting\b|escalation summary|escalate.*manager|github issue|"
    r"issue draft|engineering issue|bug report|message banao|reply likh",
    re.I,
)
URDU_RE = re.compile(r"urdu|roman|\bbhej\b|\blikh\b|\bbatao\b", re.I)


def _cid() -> str:
    return "call_" + uuid.uuid4().hex[:8]


def _tool_call(name: str, args: dict[str, Any]) -> dict[str, Any]:
    return {"name": name, "args": args, "id": _cid()}


def _ai(content: str = "", tool_calls: list[dict[str, Any]] | None = None) -> AIMessage:
    if tool_calls:
        return AIMessage(content="", tool_calls=tool_calls)
    return AIMessage(content=content)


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


def _parse_payload(raw: str) -> Any:
    s = raw.strip()
    if s.startswith("{") or s.startswith("["):
        try:
            return json.loads(s)
        except (json.JSONDecodeError, TypeError):
            return raw
    return raw


def _pkr(value) -> str:
    if isinstance(value, (int, float)):
        return f"{int(value):,}"
    return str(value)


def _top_dicts(tool_msgs: list[ToolMessage]) -> list[dict]:
    out: list[dict] = []
    for m in tool_msgs:
        data = _parse_payload(_text(m))
        rows = data if isinstance(data, list) else [data]
        for r in rows:
            if isinstance(r, dict) and "error" not in r:
                out.append(r)
    return out


def extract_customer_name(question: str) -> str:
    for name in KNOWN_NAMES:
        if re.search(rf"\b{re.escape(name)}\b", question, re.I):
            return name
    m = re.search(r"\bcustomer\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)", question, re.I)
    if m:
        words = []
        for w in m.group(1).split():
            if w.lower() in NAME_STOPWORDS:
                break
            words.append(w)
        if words:
            return " ".join(words)
    m2 = re.search(r"\b([A-Z][a-z]+)\s+(?:ka|ki|ke)\b", question)
    if m2 and m2.group(1).lower() not in NAME_STOPWORDS:
        return m2.group(1)
    return ""


# ---------------------------------------------------------------------------
# Clean answer formatters (no raw JSON dumps)
# ---------------------------------------------------------------------------

def _unit_line(u: dict) -> str:
    return (
        f"- {u.get('unit_id')} (Block {u.get('block')}, {u.get('size_label')}, "
        f"{u.get('project_name', 'Falcon Heights')}): status {u.get('status')}, "
        f"price PKR {_pkr(u.get('price_pkr'))}, booking amount "
        f"PKR {_pkr(u.get('booking_amount_pkr'))}."
    )


def _format_plan(d: dict) -> str:
    if "error" in d:
        return f"Error: {d['error']}"
    pp = d.get("payment_plan") or {}
    if pp:
        plan_txt = (
            f"Payment plan: down payment PKR {_pkr(pp['down_payment_pkr'])} "
            f"({pp.get('down_payment_pct', '')}% down), remaining "
            f"PKR {_pkr(pp['remaining_balance_pkr'])} in {pp['installment_count']} "
            f"{pp['frequency']} installments of PKR {_pkr(pp['installment_amount_pkr'])} each."
        )
    else:
        plan_txt = f"Booking amount PKR {_pkr(d.get('booking_amount_pkr'))}."
    return (
        f"{d.get('unit_id')} ({d.get('size_label')} plot/unit, Block {d.get('block')}, "
        f"{d.get('project_name', 'Falcon Heights')}): status {d.get('status')}, "
        f"total price PKR {_pkr(d.get('price_pkr'))}. {plan_txt}"
    )


def _format_policy_section(sec: str) -> str:
    # Drop the leading markdown '# ...' header line to keep excerpts clean
    lines = [ln for ln in sec.splitlines() if ln.strip() and not ln.startswith("#")]
    return "\n".join(lines).strip()


def _summarize_inventory(msgs: list[BaseMessage]) -> str:
    blocks: list[str] = []
    for m in msgs:
        if not isinstance(m, ToolMessage):
            continue
        data = _parse_payload(_text(m))
        if isinstance(data, dict) and "error" in data:
            blocks.append(f"Note: {data['error']}")
        elif m.name == "get_unit_price_plan" and isinstance(data, dict):
            blocks.append(_format_plan(data))
        elif m.name == "search_units" and isinstance(data, list):
            if data:
                blocks.append(f"Matching units ({len(data)}):\n" + "\n".join(
                    _unit_line(u) for u in data if isinstance(u, dict)
                ))
            else:
                blocks.append("No units matched those filters in inventory DB.")
        elif m.name == "read_policy_doc" and isinstance(data, dict) and "content" in data:
            blocks.append(f"From {data.get('doc_name')}:\n{_format_policy_section(data['content'])}")
        elif m.name in ("search_policy_docs", "list_policy_docs") and isinstance(data, list):
            for item in data:
                if isinstance(item, dict) and "excerpt" in item:
                    blocks.append(f"From {item['doc_name']}:\n{_format_policy_section(item['excerpt'])}")
        elif _text(m).strip():
            blocks.append(_text(m).strip())
    unique = list(dict.fromkeys(b for b in blocks if b))
    return "\n\n".join(unique) if unique else "No matching inventory or policy data found."


def _next_inst_line(ni: dict | None) -> str:
    if not ni:
        return "Next installment: none pending (all recorded installments paid)."
    return (
        f"Next installment: PKR {_pkr(ni.get('amount_pkr'))} due {ni.get('due_date')} "
        f"(status {ni.get('status')})."
    )


def _format_booking(d: dict) -> str:
    if "error" in d:
        return f"Error: {d['error']}"
    s = (
        f"Booking {d.get('booking_id')}: customer {d.get('customer_name', d.get('customer_id'))}, "
        f"unit {d.get('unit_id')} ({d.get('size_label')}, Block {d.get('block')}), "
        f"status {d.get('status')}, total price PKR {_pkr(d.get('total_price_pkr'))}, "
        f"discount {d.get('discount_pct')}%, booked on {d.get('booking_date')}."
    )
    if "next_installment" in d:
        s += " " + _next_inst_line(d.get("next_installment"))
    return s


def _format_schedule(d: dict) -> str:
    if "error" in d:
        return f"Error: {d['error']}"
    lines = [f"Installment schedule for {d.get('booking_id')}:"]
    for r in d.get("installments", []):
        lines.append(
            f"- #{r.get('sequence')} ({r.get('installment_id')}): "
            f"PKR {_pkr(r.get('amount_pkr'))}, due {r.get('due_date')}, status {r.get('status')}."
        )
    lines.append(_next_inst_line(d.get("next_installment")))
    return "\n".join(lines)


def _format_customer_rows(rows: list, q: str) -> str:
    if not rows:
        return "No matching customer found in PropDesk DB."
    out = []
    wants_cnic = "cnic" in q
    for r in rows:
        if not isinstance(r, dict):
            continue
        parts = [
            f"{r.get('name')} ({r.get('customer_id')})",
            f"phone {r.get('phone')}",
            f"email {r.get('email')}",
        ]
        if wants_cnic:
            parts.append(f"CNIC {r.get('cnic')}")
        parts.append(f"address {r.get('address')}")
        out.append("Customer: " + ", ".join(parts) + ".")
    return "\n".join(out)


def _summarize_booking(msgs: list[BaseMessage], question: str) -> str:
    blocks: list[str] = []
    q = question.lower()
    for m in msgs:
        if not isinstance(m, ToolMessage):
            continue
        data = _parse_payload(_text(m))
        if isinstance(data, dict) and "error" in data:
            blocks.append(f"Note: {data['error']}")
        elif m.name == "find_customer_by_name" and isinstance(data, list):
            blocks.append(_format_customer_rows(data, q))
        elif m.name == "get_booking" and isinstance(data, dict):
            blocks.append(_format_booking(data))
        elif m.name == "get_installments" and isinstance(data, dict):
            blocks.append(_format_schedule(data))
        elif m.name == "get_customer_bookings" and isinstance(data, list):
            if data:
                blocks.append("Bookings on file for this customer:\n" + "\n".join(
                    f"- {b.get('booking_id')}: unit {b.get('unit_id')}, "
                    f"status {b.get('status')}, total price PKR {_pkr(b.get('total_price_pkr'))}."
                    for b in data if isinstance(b, dict)
                ))
            else:
                blocks.append("This customer has no bookings recorded yet.")
        elif m.name == "get_customer_notes" and isinstance(data, list):
            if data:
                blocks.append("Customer notes:\n" + "\n".join(
                    f"- {n.get('note')}" for n in data if isinstance(n, dict)
                ))
            else:
                blocks.append("No customer notes recorded.")
        elif _text(m).strip():
            blocks.append(_text(m).strip())
    unique = list(dict.fromkeys(b for b in blocks if b))
    return "\n\n".join(unique) if unique else "No matching booking or customer data found."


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

    # -- prior tool call inspection (prevents infinite tool loops) -----------
    @staticmethod
    def _prior_calls(messages: list[BaseMessage]) -> list[dict[str, Any]]:
        return [
            tc for m in messages if isinstance(m, AIMessage) for tc in (m.tool_calls or [])
        ]

    @staticmethod
    def _tool_messages(messages: list[BaseMessage]) -> list[ToolMessage]:
        return [m for m in messages if isinstance(m, ToolMessage)]

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        question = next((_text(m) for m in reversed(messages)
                         if getattr(m, "type", None) == "human"), "")

        if "MemoryUpdate" in self.tool_names:
            return ChatResult(generations=[ChatGeneration(message=_ai(
                "", tool_calls=[{
                    "name": "MemoryUpdate", "id": _cid(),
                    "args": {"facts": fake_facts(question)},
                }]))])

        # Comms specialist returns clean formatted draft directly from its tool
        if "draft_customer_message" in self.tool_names:
            return self._comms_specialist(messages, question)

        tnames = set(self.tool_names)
        is_inventory_spec = bool(tnames & {"search_units", "get_unit_price_plan"})
        is_booking_spec = "find_customer_by_name" in tnames
        is_supervisor = bool(tnames & DELEGATES) or (
            "send_customer_reply" in tnames and not is_inventory_spec and not is_booking_spec
        )

        if is_inventory_spec:
            return self._inventory_specialist(messages, question)
        if is_booking_spec:
            return self._booking_specialist(messages, question)
        if is_supervisor:
            return self._supervisor(messages, question)

        last = messages[-1]
        if isinstance(last, ToolMessage):
            return ChatResult(generations=[ChatGeneration(
                message=_ai(f"Here is what I found: {_text(last)[:1500]}"))])
        return ChatResult(generations=[ChatGeneration(
            message=_ai(f"(fake model) You asked: {question[:200]}"))])

    # -- Supervisor ----------------------------------------------------------
    def _supervisor(self, messages, question: str) -> ChatResult:
        tnames = set(self.tool_names)
        tool_msgs = self._tool_messages(messages)
        if tool_msgs and isinstance(messages[-1], ToolMessage):
            parts = [_text(m).strip() for m in tool_msgs if _text(m).strip()]
            # Only combine the latest batch of tool outputs
            last_batch: list[str] = []
            for m in reversed(messages):
                if isinstance(m, ToolMessage):
                    last_batch.append(_text(m).strip())
                else:
                    break
            if last_batch:
                return ChatResult(generations=[ChatGeneration(
                    message=_ai("\n\n".join(dict.fromkeys(reversed(last_batch)))[:4000]))])
            return ChatResult(generations=[ChatGeneration(
                message=_ai("\n\n".join(dict.fromkeys(parts))[:4000]))])

        q = question.lower()
        # 1. Explicit SEND -> HITL-gated supervisor tool
        if "send_customer_reply" in tnames and SEND_RE.search(q):
            return ChatResult(generations=[ChatGeneration(
                message=_ai("", tool_calls=[self._send_reply_call(question)]))])

        # 2. Draft / escalation summary / issue draft -> comms specialist only
        if DELEGATE_COMMS in tnames and COMMS_RE.search(q) and "send" not in q.split():
            return ChatResult(generations=[ChatGeneration(
                message=_ai("", tool_calls=[_tool_call(DELEGATE_COMMS, {"question": question})]))])

        # 3. Domain routing (single or parallel multi-part)
        b_id_in_q = bool(re.search(r"\bb-\d+\b|\bcu-\d+\b", q))
        wants_inv = (bool(POLICY_RE.search(q)) or "marla" in q or "plot" in q
                     or "availability" in q or "available" in q
                     or bool(re.search(r"\bfh-[a-z0-9-]+", q)))
        book_signal = bool(BOOK_SIGNAL_RE.search(q))
        wants_book = book_signal or ("booking" in q and not wants_inv)
        if not wants_inv and "price" in q and not b_id_in_q:
            wants_inv = True

        calls: list[dict[str, Any]] = []
        if wants_inv and DELEGATE_INV in tnames:
            calls.append(_tool_call(DELEGATE_INV, {"question": question}))
        if wants_book and DELEGATE_BOOK in tnames:
            calls.append(_tool_call(DELEGATE_BOOK, {"question": question}))

        if calls:
            return ChatResult(generations=[ChatGeneration(
                message=_ai("", tool_calls=calls))])
        return ChatResult(generations=[ChatGeneration(message=_ai(
            "(fake model) Ask me about Falcon Heights availability/prices/payment plans, "
            "policy rules, booking installments (B-102), customer details, or ask me "
            f"to draft a customer message. Your message: {question[:160]}"
        ))])

    # -- Inventory & Policy specialist ---------------------------------------
    def _inventory_specialist(self, messages, question: str) -> ChatResult:
        tnames = set(self.tool_names)
        prior = self._prior_calls(messages)
        called_names = {tc["name"] for tc in prior}
        plan_done = {
            str(tc["args"].get("unit_id", "")).upper() for tc in prior
            if tc["name"] == "get_unit_price_plan"
        }
        q = question.lower()
        calls: list[dict[str, Any]] = []

        if (POLICY_RE.search(q) and "search_policy_docs" in tnames
                and "search_policy_docs" not in called_names):
            calls.append(_tool_call("search_policy_docs", {
                "query": question[:200], "max_results": 3,
            }))

        unit_ids = list(dict.fromkeys(re.findall(r"FH-[A-Z0-9-]+", question.upper())))
        if "get_unit_price_plan" in tnames:
            for uid in unit_ids[:3]:
                if uid not in plan_done:
                    calls.append(_tool_call("get_unit_price_plan", {"unit_id": uid}))

        if (not unit_ids and UNIT_SEARCH_RE.search(q)
                and "search_units" in tnames and "search_units" not in called_names):
            args: dict[str, Any] = {}
            size_m = re.search(r"(\d+(?:\.\d+)?)\s*marla", q)
            if size_m:
                args["size_marla"] = float(size_m.group(1))
            if re.search(r"apartment|1\s*bed|flat", q):
                args["category"] = "apartment"
            if "available" in q or "availability" in q:
                args["status"] = "available"
            elif "held" in q:
                args["status"] = "held"
            elif "sold" in q:
                args["status"] = "sold"
            calls.append(_tool_call("search_units", args))

        if calls:
            return ChatResult(generations=[ChatGeneration(message=_ai("", tool_calls=calls))])

        tmsgs = self._tool_messages(messages)
        answer = (_summarize_inventory(tmsgs) if tmsgs else
                  "Please provide a unit size (e.g. 5 marla), unit ID (e.g. FH-5M-102) or policy topic.")
        return ChatResult(generations=[ChatGeneration(message=_ai(answer))])

    # -- Booking & Customer specialist ---------------------------------------
    def _booking_specialist(self, messages, question: str) -> ChatResult:
        tnames = set(self.tool_names)
        prior = self._prior_calls(messages)
        tmsgs = self._tool_messages(messages)

        b_lookups = {str(tc["args"].get("booking_id", "")).upper() for tc in prior
                     if tc["name"] == "get_booking"}
        inst_lookups = {str(tc["args"].get("booking_id", "")).upper() for tc in prior
                        if tc["name"] == "get_installments"}
        cust_bk_lookups = {str(tc["args"].get("customer_id", "")).upper() for tc in prior
                           if tc["name"] == "get_customer_bookings"}
        cust_notes_lookups = {str(tc["args"].get("customer_id", "")).upper() for tc in prior
                              if tc["name"] == "get_customer_notes"}
        name_lookups = {str(tc["args"].get("name", "")).lower() for tc in prior
                        if tc["name"] == "find_customer_by_name"}

        b_ids_q = [f"B-{n}" for n in re.findall(r"\bB-(\d+)\b", question, re.I)]
        if not b_ids_q:
            m_bk = re.search(r"\bbooking\s*#?\s*(\d{3,})\b", question, re.I)
            if m_bk:
                b_ids_q = [f"B-{m_bk.group(1)}"]
        b_ids_q = list(dict.fromkeys(b_ids_q))
        cu_ids_q = list(dict.fromkeys(
            c.upper() for c in re.findall(r"\bCU-\d+\b", question, re.I)
        ))

        q = question.lower()
        calls: list[dict[str, Any]] = []

        # Step 1: direct booking ID from question -> get_booking (+ schedule if asked)
        if "get_booking" in tnames:
            for bid in b_ids_q[:3]:
                if bid not in b_lookups:
                    calls.append(_tool_call("get_booking", {"booking_id": bid}))
                    if (re.search(r"schedule|all installments|history|list of installments", q)
                            and "get_installments" in tnames and bid not in inst_lookups):
                        calls.append(_tool_call("get_installments", {"booking_id": bid}))

        # Step 1b: customer lookup by ID or name
        if "find_customer_by_name" in tnames:
            if cu_ids_q and cu_ids_q[0].lower() not in name_lookups and not b_ids_q:
                calls.append(_tool_call("find_customer_by_name", {"name": cu_ids_q[0]}))
            else:
                cname = extract_customer_name(question)
                if cname and cname.lower() not in name_lookups:
                    calls.append(_tool_call("find_customer_by_name", {"name": cname}))

        # Step 2/3: follow-up hops once first-round results are back
        if not calls and tmsgs:
            dicts = _top_dicts(tmsgs)
            found_cu = list(dict.fromkeys(
                [c for c in cu_ids_q] + [str(d["customer_id"]) for d in dicts if "customer_id" in d]
            ))
            found_b = list(dict.fromkeys(
                [b.upper() for b in b_ids_q] + [str(d["booking_id"]).upper() for d in dicts if "booking_id" in d]
            ))
            wants_bk_info = bool(re.search(
                r"installment|instalment|due|overdue|booking|payment|schedule", q))

            if (not b_ids_q and wants_bk_info and found_cu
                    and "get_customer_bookings" in tnames):
                cid0 = found_cu[0]
                if cid0 not in cust_bk_lookups:
                    calls.append(_tool_call("get_customer_bookings", {"customer_id": cid0}))

            if "note" in q and found_cu and "get_customer_notes" in tnames:
                cid0 = found_cu[0]
                if cid0 not in cust_notes_lookups:
                    calls.append(_tool_call("get_customer_notes", {"customer_id": cid0}))

            if (not calls and wants_bk_info and found_b and "get_booking" in tnames):
                for bid in found_b[:3]:
                    if bid not in b_lookups:
                        calls.append(_tool_call("get_booking", {"booking_id": bid}))

        if calls:
            return ChatResult(generations=[ChatGeneration(message=_ai("", tool_calls=calls))])

        answer = (_summarize_booking(tmsgs, question) if tmsgs else
                  "Please provide a booking ID (e.g. B-102), customer ID (CU-101) or customer name (Ali).")
        return ChatResult(generations=[ChatGeneration(message=_ai(answer))])

    # -- Comms & Escalation specialist ---------------------------------------
    def _comms_specialist(self, messages, question: str) -> ChatResult:
        prior = self._prior_calls(messages)
        called_names = {tc["name"] for tc in prior}
        tmsgs = self._tool_messages(messages)

        if called_names & {"draft_customer_message", "build_escalation_summary", "draft_engineering_issue"}:
            text = _text(messages[-1]).strip() if isinstance(messages[-1], ToolMessage) else ""
            if not text and tmsgs:
                text = _text(tmsgs[-1]).strip()
            return ChatResult(generations=[ChatGeneration(message=_ai(text or "Draft ready."))])

        q = question.lower()
        cust_ref = ""
        m_ref = re.search(r"\b(B-\d+|CU-\d+)\b", question, re.I)
        if m_ref:
            cust_ref = m_ref.group(1).upper()
        cname = extract_customer_name(question)
        prio = "high" if re.search(r"urgent|high priority|asap", q) else "normal"
        lang = "roman_urdu" if URDU_RE.search(q) else "en"
        channel = "whatsapp"
        if "email" in q:
            channel = "email"
        elif "sms" in q:
            channel = "sms"

        facts_m = re.search(r"\b(?:saying|saying that|that says)\s+(.+)$", question, re.I | re.S)
        facts = facts_m.group(1).strip() if facts_m else question

        if re.search(r"github.*issue|issue.*github|engineering issue|bug report|issue draft", q):
            call = _tool_call("draft_engineering_issue", {
                "title": (f"{cname} / {cust_ref} - PropDesk issue" if (cname or cust_ref) else question[:80]),
                "details": question,
                "severity": prio if prio != "normal" else "medium",
            })
        elif "escalat" in q or "handoff summary" in q:
            call = _tool_call("build_escalation_summary", {
                "issue": question[:250],
                "customer_ref": cust_ref or cname,
                "priority": prio,
                "evidence": facts,
            })
        else:
            call = _tool_call("draft_customer_message", {
                "customer_name": cname or "Customer",
                "facts": facts,
                "language": lang,
                "channel": channel,
            })
        return ChatResult(generations=[ChatGeneration(message=_ai("", tool_calls=[call]))])

    @staticmethod
    def _send_reply_call(question: str) -> dict[str, Any]:
        cust = re.search(r"\b(CU-\d+|B-\d+|C\d+)\b", question, re.I)
        subj = re.search(r"subject\s+(.+?)\s+body\s+", question, re.I)
        body = re.search(r"body\s+(.+)$", question, re.I)
        return _tool_call("send_customer_reply", {
            "customer_id": cust.group(1).upper() if cust else "C101",
            "subject": subj.group(1).strip() if subj else "PropDesk update",
            "body": body.group(1).strip() if body else "Your request has been reviewed.",
        })
