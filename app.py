"""PropDesk AI chat UI. Run: uv run streamlit run app.py"""
import uuid

import streamlit as st
from langgraph.types import Command

from safedesk.agent import build_agent
from safedesk.audit import log_hitl_decision
from safedesk.memory import get_provider
from safedesk.observability import (
    Trace,
    extract_trace_id,
    flush,
    langfuse_enabled,
    merge_tags,
    new_trace_id,
    record_hitl_decision,
    trace_url,
    traced,
)
from safedesk.persistence import open_state
from safedesk.ui_helpers import cost_chip, guardrail_banner, source_lines
from safedesk.user_context import UserContext

ROLE_OPTIONS = {"manager": "Manager (Rank 1) — full PII", "agent": "Agent (Rank 2) — masked PII"}
USERS = {
    "u-manager": ("Hamza (Manager)", "manager"),
    "u-agent": ("Sara (Agent)", "agent"),
}

st.set_page_config(page_title="PropDesk AI")
st.title("PropDesk AI - Sales & Booking Support")
st.caption("PrimeBuild Developers · Falcon Heights (internal copilot, $0 demo stack)")


@st.cache_resource
def system():
    state = open_state()
    trace = Trace()
    return build_agent(checkpointer=state.checkpointer, store=state.store, trace=trace), state, trace


agent, state, trace = system()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = uuid.uuid4().hex[:8]
if "last_trace_id" not in st.session_state:
    st.session_state.last_trace_id = None
if "active_user" not in st.session_state:
    st.session_state.active_user = "u-manager"
if "active_role" not in st.session_state:
    st.session_state.active_role = USERS[st.session_state.active_user][1]


def current_user() -> UserContext:
    uid = st.session_state.active_user
    role = st.session_state.active_role
    name = USERS.get(uid, (uid, role))[0]
    return UserContext(user_id=uid, name=name, role=role)


def base_cfg() -> dict:
    return {"configurable": {"thread_id": st.session_state.thread_id}}


def render_sidebar():
    st.sidebar.subheader("Login (demo)")
    st.sidebar.selectbox(
        "User",
        options=list(USERS.keys()),
        format_func=lambda uid: f"{USERS[uid][0]} [{uid}]",
        key="active_user",
    )
    st.sidebar.selectbox(
        "Role (RBAC)",
        options=list(ROLE_OPTIONS.keys()),
        format_func=lambda r: ROLE_OPTIONS[r],
        key="active_role",
    )
    st.sidebar.caption(f"active: {user.name} · {ROLE_OPTIONS.get(user.role, user.role)}")
    st.sidebar.caption(f"thread: {st.session_state.thread_id}")
    st.sidebar.caption(cost_chip(None))

    if st.sidebar.button("New chat"):
        st.session_state.thread_id = uuid.uuid4().hex[:8]
        st.session_state.last_trace_id = None
        st.session_state.pop("pending_interrupt", None)
        trace.events.clear()
        trace.langfuse_trace_id = None
        trace.langfuse_trace_url = None
        st.rerun()

    st.sidebar.subheader("Context")
    st.sidebar.write("- Project: Falcon Heights (PrimeBuild Developers)")
    st.sidebar.write(f"- Role: {ROLE_OPTIONS.get(user.role, user.role)}")
    st.sidebar.write("- Data: local SQLite + policy docs (MCP)")

    st.sidebar.subheader("Memory")
    facts = get_provider(state.store).list(user.user_id)
    for f in facts[:10]:
        st.sidebar.write("- " + f)
    if not facts:
        st.sidebar.caption("No remembered facts yet.")

    st.sidebar.subheader("Trace / Sources")
    if trace.langfuse_trace_id:
        st.sidebar.caption(f"Langfuse trace_id: {trace.langfuse_trace_id}")
        if trace.langfuse_trace_url:
            st.sidebar.markdown(f"[Open in Langfuse]({trace.langfuse_trace_url})")
    elif not langfuse_enabled():
        st.sidebar.caption("Langfuse: off (set LANGFUSE_PUBLIC_KEY & LANGFUSE_SECRET_KEY in .env)")
    sources = source_lines([str(e) for e in trace.events])
    if sources:
        st.sidebar.caption("Sources/tools used (latest):")
        for s in sources:
            st.sidebar.caption(s)
    for ev in trace.events[-8:]:
        st.sidebar.caption(str(ev))


def update_trace_panel(config: dict) -> None:
    tid = extract_trace_id(config)
    trace.langfuse_trace_id = tid
    trace.langfuse_trace_url = trace_url(tid) if tid else None
    if tid:
        st.session_state.last_trace_id = tid


def render_messages():
    messages = agent.get_state(base_cfg()).values.get("messages", [])
    for msg in messages:
        if msg.type in ("human", "ai") and msg.content:
            text = str(msg.content)
            with st.chat_message("user" if msg.type == "human" else "assistant"):
                st.write(text)
                if msg.type == "ai":
                    banner = guardrail_banner(text)
                    if banner:
                        kind, label = banner
                        (st.error if kind == "blocked" else st.warning)(label)


def handle_interrupt(out):
    interrupts = out.get("__interrupt__", [])
    if not interrupts:
        return False
    req = interrupts[0].value
    action = req["action_requests"][0]
    tool_name = action["name"]
    args = dict(action.get("args", {}))
    st.warning(f"Approval required before risky action: `{tool_name}`")
    st.caption("Action type: " + tool_name)
    st.json({"tool": tool_name, "args": args})
    decision = st.radio("Decision", ["approve", "edit", "reject"], key="decision")

    edited_args = dict(args)
    if args:
        st.caption("Edit args (used only when decision=edit)")
        for k, v in args.items():
            edited_args[k] = st.text_area(f"{k}", value=str(v), key=f"edit_{tool_name}_{k}")
    reject_reason = st.text_input("Reject reason (optional)", key="reject_reason")

    if decision == "edit":
        st.subheader("Diff (original vs edited)")
        diff = {k: {"before": args.get(k), "after": edited_args.get(k)}
                for k in sorted(set(args) | set(edited_args)) if args.get(k) != edited_args.get(k)}
        st.json(diff or {"info": "no changes"})

    if st.button("Submit decision"):
        if decision == "edit":
            edited = {"name": tool_name, "args": edited_args}
            payload = {"decisions": [{"type": "edit", "edited_action": edited}]}
            final_args = edited_args
        elif decision == "reject":
            msg = reject_reason.strip() or "Rejected by human reviewer."
            payload = {"decisions": [{"type": "reject", "message": msg}]}
            final_args = None
        else:
            payload = {"decisions": [{"type": "approve"}]}
            final_args = args

        run_cfg = traced(
            base_cfg(),
            user_id=user.user_id,
            thread_id=st.session_state.thread_id,
            tags=["ui", "flow:hitl", f"hitl:{decision}", f"tool:{tool_name}"],
            trace_id=st.session_state.last_trace_id,
            metadata={"flow": "hitl_resume", "hitl_decision": decision, "tool_name": tool_name},
        )
        run_cfg = merge_tags(run_cfg, f"hitl:{decision}")
        record_hitl_decision(decision, tool_name=tool_name, trace_id=extract_trace_id(run_cfg))
        log_hitl_decision(
            thread_id=st.session_state.thread_id,
            actor_user_id=user.user_id,
            role=user.role,
            action=tool_name,
            tool_name=tool_name,
            args=args,
            decision=decision,
            edited_args=final_args if decision == "edit" else None,
            result={"reject_reason": reject_reason} if decision == "reject" else {"status": "submitted"},
        )

        out2 = agent.invoke(Command(resume=payload), config=run_cfg, context=user)
        flush()
        update_trace_panel(run_cfg)
        if "__interrupt__" in out2:
            st.session_state["pending_interrupt"] = out2
        else:
            st.session_state.pop("pending_interrupt", None)
        st.rerun()
    return True


user = current_user()
render_sidebar()
render_messages()

pending = st.session_state.get("pending_interrupt")
if pending and handle_interrupt(pending):
    st.stop()
elif prompt := st.chat_input("Ask about units, prices, installments, policies..."):
    st.chat_message("user").write(prompt)
    trace.events.clear()
    run_cfg = traced(
        base_cfg(),
        user_id=user.user_id,
        thread_id=st.session_state.thread_id,
        tags=["ui", "flow:chat"],
        trace_id=new_trace_id(),
        metadata={"flow": "chat", "channel": "streamlit"},
        role=getattr(user, "role", None),
    )
    out = agent.invoke({"messages": [("user", prompt)]}, config=run_cfg, context=user)
    flush()
    update_trace_panel(run_cfg)
    if "__interrupt__" in out:
        st.session_state["pending_interrupt"] = out
        st.rerun()
    answer = str(out["messages"][-1].content)
    with st.chat_message("assistant"):
        st.write(answer)
        banner = guardrail_banner(answer)
        if banner:
            kind, label = banner
            (st.error if kind == "blocked" else st.warning)(label)
