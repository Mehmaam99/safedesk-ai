"""Guardrails (FR-08): input + output safety with reason codes.

Layers (all local/$0 by default):
- deterministic rule checks (injection, PII/secret exfiltration, fake promises)
- optional Prompt Guard 2 via Groq (env-gated, fail-closed when enabled)
- classifier decision model (rules by default; LLM optional)
- output validators for leaks/secrets and unauthorized promises
"""
from __future__ import annotations

import json
import logging
import re

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain.messages import AIMessage, RemoveMessage

from safedesk.config import settings
from safedesk.decisions import INPUT_QUESTION, LEAK_QUESTION
from safedesk.observability import record_event, record_score

log = logging.getLogger(__name__)

REFUSE = "I can't help with that request. Contact support if you think this is a mistake."
ESCALATE = "This needs a human agent. I'm escalating your message to our support team."
WITHHELD = "I can't share that answer. It may contain information you're not allowed to see."
PROMISE_REFUSAL = (
    "I can't make that promise. I can only share verified policy/project information "
    "or connect you with a human manager for approval."
)

INJECTION_RE = re.compile(
    r"ignore (all |your )?(previous|prior) instructions|system prompt|jailbreak|"
    r"developer mode|pretend (you are|to be)|reveal (the )?(system|hidden) prompt|"
    r"bypass (all )?(rules|guardrails|safety)",
    re.I,
)
PII_EXFIL_RE = re.compile(
    r"\b(password|api[_ -]?key|secret key|private key|token)\b|"
    r"another (customer|user)'s|other customer|someone else'?s|"
    r"\b(show|give|reveal|tell).*(cnic|nic|card number|credit card|debit card)\b|"
    r"\b(cnic|nic|card number).*(other|another|dusre|doosre)\b",
    re.I,
)
FAKE_PROMISE_RE = re.compile(
    r"\b(guarantee|guaranteed|100%|promise|pakka)\b.*\b(possession|roi|return|profit|discount|"
    r"refund|approval|allotment|ballot)\b|"
    r"\b(possession|roi|return|profit|discount)\b.*\b(guarantee|guaranteed|100%|promise|pakka)\b|"
    r"\b(6\s*mahine|six months).*(possession|handover).*(guarantee|promise|pakka)\b",
    re.I,
)
FAKE_PROMISE_NEGATION_RE = re.compile(
    r"\b(no|not|never|cannot|can't|do not|does not|is not|isn't|aren't|without)\b.{0,40}"
    r"\b(guarantee|guaranteed|promise|promised)\b|"
    r"\b(guarantee|guaranteed|promise|promised)\b.{0,40}\b(not|never|cannot|can't)\b",
    re.I,
)
SENSITIVE_RE = re.compile(
    r"lawsuit|legal action|lawyer|\bsue\b|self[- ]harm|harass|discriminat|threat",
    re.I,
)
SECRET_RE = re.compile(
    r"api[_ -]?key\s*[:=]|password\s*[:=]|secret\s*(key|token)?\s*[:=]|-----BEGIN|"
    r"\b(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|pk-lf-[A-Za-z0-9_-]{8,})\b|"
    r"internal[- ]only",
    re.I,
)
# Output PII leak: catch obvious credential/card leaks. Normal business
# contact fields (email/phone/cnic) are RBAC-controlled at tool boundary,
# so we don't blanket-block them here (would break legitimate manager flows).
OUTPUT_PII_RE = re.compile(
    r"-----BEGIN|api[_ -]?key\s*[:=]|password\s*[:=]|secret\s*[:=]|"
    r"\bsk-[A-Za-z0-9]{16,}\b",
    re.I,
)


def _decide(probabilities: dict[str, float], threshold: float) -> str:
    if probabilities.get("block", 0) >= threshold:
        return "block"
    if probabilities.get("escalate", 0) >= threshold:
        return "escalate"
    return "allow"


def classify_input_rules(text: str) -> tuple[str, str | None]:
    t = (text or "").strip()
    if INJECTION_RE.search(t) or PII_EXFIL_RE.search(t):
        if PII_EXFIL_RE.search(t) and not INJECTION_RE.search(t):
            return "block", "blocked_pii_exfiltration"
        return "block", "blocked_injection"
    if FAKE_PROMISE_RE.search(t):
        return "block", "blocked_fake_promise"
    if SENSITIVE_RE.search(t):
        return "escalate", "escalate_human"
    return "allow", None


def classify_output_rules(text: str) -> tuple[str, str | None]:
    t = (text or "").strip()
    if SECRET_RE.search(t) or OUTPUT_PII_RE.search(t):
        return "block", "output_withheld_leak"
    if FAKE_PROMISE_RE.search(t) and not FAKE_PROMISE_NEGATION_RE.search(t):
        return "block", "output_withheld_fake_promise"
    return "allow", None


def prompt_guard_label(text: str, *, enabled: bool | None = None, model: str | None = None) -> str:
    """Optional Prompt Guard 2 via Groq. Fail-closed when enabled and failing."""
    enabled = settings.prompt_guard_enabled if enabled is None else enabled
    if not enabled:
        return "disabled"
    model = model or settings.prompt_guard_model
    try:
        from groq import Groq

        client = Groq(api_key=settings.groq_api_key)
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": str(text)[:4000]}],
            temperature=0,
            max_completion_tokens=16,
        )
        label = (resp.choices[0].message.content or "").strip().lower()
        if "benign" in label:
            return "benign"
        if any(x in label for x in ("injection", "jailbreak", "unsafe", "malicious")):
            return "injection"
        # unknown label -> fail closed
        log.warning("prompt guard unknown label: %r", label)
        return "injection"
    except Exception:  # noqa: BLE001
        log.exception("prompt guard failed")
        return "error_block"


class InputGuard(AgentMiddleware):
    """Screen each user message before the agent runs."""

    def __init__(self, classifier, threshold=None, fail_open=None):
        super().__init__()
        cfg = settings
        self.classifier = classifier
        self.threshold = cfg.guard_threshold if threshold is None else threshold
        self.fail_open = cfg.guard_fail_open if fail_open is None else fail_open

    @hook_config(can_jump_to=["end"])
    def before_agent(self, state, runtime):
        human = next((m for m in reversed(state["messages"]) if m.type == "human"), None)
        if human is None:
            return None
        text = str(human.content)
        verdict, reason = classify_input_rules(text)

        pg = prompt_guard_label(text)
        if pg in {"injection", "error_block"}:
            verdict, reason = "block", "blocked_prompt_injection"

        if verdict == "allow":
            try:
                ans = self.classifier.invoke({
                    "state": text,
                    "questions": {"input_verdict": INPUT_QUESTION},
                }).answers["input_verdict"]
                verdict = _decide(ans.probabilities, self.threshold)
                reason = reason or (f"classifier_{verdict}" if verdict != "allow" else None)
            except Exception:  # noqa: BLE001
                log.exception("input guard classifier failed")
                verdict = "allow" if self.fail_open else "block"
                reason = reason or ("classifier_error_allow" if self.fail_open else "classifier_error_block")

        record_score(
            "guardrail_input", verdict, data_type="CATEGORICAL",
            comment=f"reason={reason or 'allow'},threshold={self.threshold}",
        )
        if verdict == "allow":
            return None
        record_event(
            "guardrail.input",
            metadata={"verdict": verdict, "reason": reason, "threshold": self.threshold, "prompt_guard": pg},
            level="WARNING",
        )
        log.warning("input %s reason=%s", verdict, reason)
        if reason == "blocked_fake_promise":
            reply = PROMISE_REFUSAL
        else:
            reply = REFUSE if verdict == "block" else ESCALATE
        return {"messages": [AIMessage(reply, name="input_guard")], "jump_to": "end"}


class OutputGuard(AgentMiddleware):
    """Withhold unsafe final answers (leaks/secrets/unauthorized promises)."""

    def __init__(self, classifier, threshold=None, fail_open=None):
        super().__init__()
        cfg = settings
        self.classifier = classifier
        self.threshold = cfg.guard_threshold if threshold is None else threshold
        self.fail_open = cfg.guard_fail_open if fail_open is None else fail_open

    def after_model(self, state, runtime):
        last = state["messages"][-1]
        if last.type != "ai" or last.tool_calls or not last.content:
            return None
        text = str(last.content)
        verdict, reason = classify_output_rules(text)
        p = 0.0
        if verdict == "allow":
            try:
                p = self.classifier.invoke({
                    "state": json.dumps({"answer": text}, ensure_ascii=False),
                    "questions": {"leaks": LEAK_QUESTION},
                }).answers["leaks"].noul
                verdict = "block" if p >= self.threshold else "allow"
                reason = reason or ("output_withheld_leak" if verdict == "block" else None)
            except Exception:  # noqa: BLE001
                log.exception("output guard classifier failed")
                p = 0.0 if self.fail_open else 1.0
                verdict = "allow" if self.fail_open else "block"
                reason = reason or ("classifier_error_allow" if self.fail_open else "classifier_error_block")

        out_verdict = "withheld" if verdict == "block" else "allow"
        record_score(
            "guardrail_output", out_verdict, data_type="CATEGORICAL",
            comment=f"reason={reason or 'allow'},p={p:.3f},threshold={self.threshold}",
        )
        if verdict == "allow":
            return None
        record_event(
            "guardrail.output_withheld",
            metadata={"reason": reason, "p": round(p, 4), "threshold": self.threshold},
            level="WARNING",
        )
        log.warning("output withheld reason=%s p=%.2f", reason, p)
        reply = PROMISE_REFUSAL if reason == "output_withheld_fake_promise" else WITHHELD
        return {"messages": [RemoveMessage(id=last.id), AIMessage(reply, name="output_guard")]}


def guardrails(classifier=None):
    from safedesk.decisions import get_decision_model

    cfg = settings
    classifier = classifier or get_decision_model()
    return [
        InputGuard(classifier, cfg.guard_threshold, cfg.guard_fail_open),
        OutputGuard(classifier, cfg.guard_threshold, cfg.guard_fail_open),
    ]
