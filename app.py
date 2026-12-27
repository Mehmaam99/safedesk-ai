"""SafeDesk AI chat UI. Run: uv run streamlit run app.py"""
import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from safedesk.run import run_agent

st.set_page_config(page_title="SafeDesk AI", page_icon="💬")
st.title("SafeDesk AI — Support Copilot")

if "history" not in st.session_state:
    st.session_state.history = []

for msg in st.session_state.history:
    role = "user" if isinstance(msg, HumanMessage) else "assistant"
    st.chat_message(role).write(msg.content)

if prompt := st.chat_input("Ask about policies or refunds..."):
    st.chat_message("user").write(prompt)
    st.session_state.history.append(HumanMessage(content=prompt))

    answer = run_agent(prompt, history=st.session_state.history[:-1])
    st.chat_message("assistant").write(answer)
    st.session_state.history.append(AIMessage(content=answer))