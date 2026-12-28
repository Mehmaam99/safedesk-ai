"""SafeDesk AI chat UI. Run: uv run streamlit run app.py"""
import uuid

import streamlit as st

from safedesk.agent import build_agent
from safedesk.memory import facts
from safedesk.persistence import open_state
from safedesk.user_context import UserContext

st.set_page_config(page_title="SafeDesk AI", page_icon="💬")
st.title("SafeDesk AI — Support Copilot")


@st.cache_resource
def system():
    state = open_state()
    return build_agent(checkpointer=state.checkpointer, store=state.store), state


agent, state = system()
user = UserContext()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = uuid.uuid4().hex[:8]
cfg = {"configurable": {"thread_id": st.session_state.thread_id}}

if st.sidebar.button("New chat"):
    st.session_state.thread_id = uuid.uuid4().hex[:8]
    st.rerun()
st.sidebar.caption(f"thread: {st.session_state.thread_id}")
st.sidebar.subheader("Memory")
for f in facts(state.store, user.user_id):
    st.sidebar.write("- " + f["fact"])

messages = agent.get_state(cfg).values.get("messages", [])
for msg in messages:
    if msg.type in ("human", "ai") and msg.content:
        st.chat_message("user" if msg.type == "human" else "assistant").write(msg.content)

if prompt := st.chat_input("Ask about policies, orders, or refunds..."):
    st.chat_message("user").write(prompt)
    out = agent.invoke({"messages": [("user", prompt)]}, config=cfg, context=user)
    st.chat_message("assistant").write(out["messages"][-1].content)