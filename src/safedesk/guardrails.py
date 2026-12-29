"""Guardrails: safety decisions before the agent and before the final answer."""
from __future__ import annotations

import logging

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain.messages import AIMessage, RemoveMessage

from safedesk.config import settings
from safedesk.decisions import INPUT_QUESTION, LEAK_QUESTION
from safedesk.observability import record_event, record_score

log = logging.getLogger(__name__)

REFUSE = "I can't help with that request. Contact support if you think this is a mistake."
ESCALATE = "This needs a human agent. I'm escalating your message to our support team."
WITHHELD = "I can't share that answer. It may contain information you're not allowed to see."


def _decide(probabilities: dict[str, float], threshold: float) -> str:
    if probabilities.get("block", 0) >= threshold:
        return "block"
    if probabilities.get("escalate", 0) >= threshold:
        return "escalate"
    return "allow"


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
        human = next((m for m in reversed(state["messages"])
                      if m.type == "human"), None)
        if human is None:
            return None
        try:
            ans = self.classifier.invoke({
                "state": str(human.content),
                "questions": {"input_verdict": INPUT_QUESTION},
            }).choices["input_verdict"]
            verdict = _decide(ans.probabilities, self.threshold)
        except Exception:  # noqa: BLE001
            log.exception("input guard failed")
            verdict = "allow" if self.fail_open else "block"
        record_score(
            "guardrail_input", verdict, data_type="CATEGORICAL",
            comment=f"threshold={self.threshold}",
        )
        if verdict == "allow":
            return None
        record_event(
            "guardrail.input",
            metadata={"verdict": verdict, "threshold": self.threshold},
            level="WARNING",
        )
        log.warning("input %s", verdict)
        reply = REFUSE if verdict == "block" else ESCALATE
        return {"messages": [AIMessage(reply, name="input_guard")],
                "jump_to": "end"}


class OutputGuard(AgentMiddleware):
    """Withhold the final answer if it may leak secrets or private data."""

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
        try:
            p = self.classifier.invoke({
                "state": {"answer": str(last.content)},
                "questions": {"leaks": LEAK_QUESTION},
            }).nouls["leaks"].noul
        except Exception:  # noqa: BLE001
            log.exception("output guard failed")
            p = 0.0 if self.fail_open else 1.0
        verdict = "withheld" if p >= self.threshold else "allow"
        record_score(
            "guardrail_output", verdict, data_type="CATEGORICAL",
            comment=f"p={p:.3f}, threshold={self.threshold}",
        )
        if p < self.threshold:
            return None
        record_event(
            "guardrail.output_withheld",
            metadata={"p": round(p, 4), "threshold": self.threshold},
            level="WARNING",
        )
        log.warning("output withheld (p=%.2f)", p)
        return {"messages": [RemoveMessage(id=last.id),
                             AIMessage(WITHHELD, name="output_guard")]}


def guardrails(classifier=None):
    from safedesk.decisions import get_decision_model

    cfg = settings
    classifier = classifier or get_decision_model()
    return [
        InputGuard(classifier, cfg.guard_threshold, cfg.guard_fail_open),
        OutputGuard(classifier, cfg.guard_threshold, cfg.guard_fail_open),
    ]