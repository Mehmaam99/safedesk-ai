"""PropDesk AI chat UI. Run: uv run streamlit run app.py"""
import uuid

import streamlit as st
from langgraph.types import Command

from safedesk.agent import build_agent
from safedesk.memory import facts
from safedesk.observability import Trace, traced
from safedesk.persistence import open_state
from safedesk.user_context import UserContext

st.set_page_config(page_title="PropDesk AI")
st.title("PropDesk AI - Sales & Booking Support")


@st.cache_resource
def system():
    state = open_state()
    trace = Trace()
    return build_agent(checkpointer=state.checkpointer, store=state.store, trace=trace), state, trace


agent, state, trace = system()
user = UserContext()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = uuid.uuid4().hex[:8]
cfg = traced({"configurable": {"thread_id": st.session_state.thread_id}},
             user_id=user.user_id, thread_id=st.session_state.thread_id, tags=["ui"])


def render_sidebar():
    if st.sidebar.button("New chat"):
        st.session_state.thread_id = uuid.uuid4().hex[:8]
        st.rerun()
    st.sidebar.caption(f"thread: {st.session_state.thread_id}")
    st.sidebar.subheader("Memory")
    for f in facts(state.store, user.user_id):
        st.sidebar.write("- " + f["fact"])
    st.sidebar.subheader("Trace (last steps)")
    for ev in trace.events[-10:]:
        st.sidebar.caption(str(ev))


def render_messages():
    messages = agent.get_state(cfg).values.get("messages", [])
    for msg in messages:
        if msg.type in ("human", "ai") and msg.content:
            st.chat_message("user" if msg.type == "human" else "assistant").write(msg.content)


def handle_interrupt(out):
    interrupts = out.get("__interrupt__", [])
    if not interrupts:
        return False
    req = interrupts[0].value
    action = req["action_requests"][0]
    st.warning("Approval required before risky action")
    st.json(action)
    decision = st.radio("Decision", ["approve", "edit", "reject"], key="decision")
    edited_body = st.text_area(
        "Edited body (only for edit)",
        value=str(action["args"].get("body", "")),
        key="edited_body",
    )
    if st.button("Submit decision"):
        if decision == "edit":
            edited = {"name": action["name"], "args": {**action["args"], "body": edited_body}}
            payload = {"decisions": [{"type": "edit", "edited_action": edited}]}
        elif decision == "reject":
            payload = {"decisions": [{"type": "reject", "message": "Rejected by human reviewer."}]}
        else:
            payload = {"decisions": [{"type": "approve"}]}
        out2 = agent.invoke(Command(resume=payload), config=cfg, context=user)
        if "__interrupt__" in out2:
            st.session_state["pending_interrupt"] = out2
        else:
            st.session_state.pop("pending_interrupt", None)
        st.rerun()
    return True


render_sidebar()
render_messages()

pending = st.session_state.get("pending_interrupt")
if pending and handle_interrupt(pending):
    st.stop()
elif prompt := st.chat_input("Ask about units, prices, installments, policies..."):
    st.chat_message("user").write(prompt)
    trace.events.clear()
    out = agent.invoke({"messages": [("user", prompt)]}, config=cfg, context=user)
    if "__interrupt__" in out:
        st.session_state["pending_interrupt"] = out
        st.rerun()
    st.chat_message("assistant").write(out["messages"][-1].content)
