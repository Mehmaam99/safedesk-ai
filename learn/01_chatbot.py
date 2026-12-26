"""CLI chat demo: uv run python learn/01_chatbot.py"""
from langchain_core.messages import AIMessage, HumanMessage

from safedesk.chat import reply

history = []
print("SafeDesk AI (type 'quit' to exit)")
while True:
    text = input("You: ").strip()
    if text.lower() == "quit":
        break
    answer = reply(text, history=history)
    print(f"Bot: {answer}")
    history += [HumanMessage(content=text), AIMessage(content=answer)]