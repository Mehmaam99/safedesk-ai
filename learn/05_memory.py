from langgraph.store.memory import InMemoryStore

from safedesk.memory import facts, save_fact

store = InMemoryStore()
save_fact(store, "u1", "Prefers Urdu replies")
save_fact(store, "u1", "VIP customer")
print(facts(store, "u1"))