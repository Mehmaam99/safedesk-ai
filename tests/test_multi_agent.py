from langchain.agents import create_agent
from langchain.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from safedesk.agent import build_agent
from safedesk.agents import as_tool, specialist_tool_map, team
from safedesk.fake_model import FakeModel
from safedesk.models import get_model
from safedesk.run import run_agent
from safedesk.user_context import UserContext

INNER_MCP_NAMES = {
    "search_units", "get_unit_price_plan", "find_customer_by_name", "get_booking",
    "get_installments", "get_customer_bookings", "get_customer_notes",
    "list_policy_docs", "read_policy_doc", "search_policy_docs",
}


def test_supervisor_delegates_to_inventory_and_booking_in_parallel() -> None:
    agent = build_agent()
    out = agent.invoke(
        {"messages": [("user",
                       "Which 5 marla plots are available and what is the next installment due for B-102?")]},
        config={"configurable": {"thread_id": "t-multi-pd"}},
        context=UserContext(user_id="u1"),
    )
    first_ai_calls = next(
        [c["name"] for c in m.tool_calls] for m in out["messages"]
        if isinstance(m, AIMessage) and m.tool_calls
    )
    assert set(first_ai_calls) == {"ask_inventory_policy_agent", "ask_booking_customer_agent"}

    # Context/tool isolation: inner MCP ToolMessages never enter supervisor state
    sup_tools = {m.name for m in out["messages"] if isinstance(m, ToolMessage)}
    assert sup_tools == {"ask_inventory_policy_agent", "ask_booking_customer_agent"}
    assert not (sup_tools & INNER_MCP_NAMES)

    final = str(out["messages"][-1].content)
    assert "FH-5M-102" in final and "4,500,000" in final
    assert "300,000" in final and "2027-01-15" in final


def test_least_privilege_tool_sets_per_specialist() -> None:
    tmap = specialist_tool_map()
    inv_names = {t.name for t in tmap["inventory_policy"]}
    book_names = {t.name for t in tmap["booking_customer"]}
    comms_names = {t.name for t in tmap["comms_escalation"]}

    assert inv_names == {
        "search_units", "get_unit_price_plan",
        "list_policy_docs", "read_policy_doc", "search_policy_docs",
    }
    assert book_names == {
        "find_customer_by_name", "get_booking", "get_installments",
        "get_customer_bookings", "get_customer_notes",
    }
    assert comms_names == {
        "draft_customer_message", "build_escalation_summary", "draft_engineering_issue",
    }

    # Cross-domain isolation: inventory cannot see customer PII, booking cannot
    # see unit pricing or policy docs, comms cannot touch DB at all.
    assert not (inv_names & book_names)
    assert comms_names.isdisjoint(inv_names | book_names)

    # Supervisor gets delegate tools, not raw MCP tools or direct draft tools
    sup_tools = {t.name for t in team(get_model("fake"))}
    assert sup_tools == {
        "ask_inventory_policy_agent", "ask_booking_customer_agent", "ask_comms_escalation_agent",
    }


def test_comms_draft_delegation_never_sends_or_interrupts() -> None:
    agent = build_agent()
    out = agent.invoke(
        {"messages": [("user",
                       "Draft a WhatsApp message in Urdu to Ali saying PKR 300,000 is due on 2027-01-15") ]},
        config={"configurable": {"thread_id": "t-comms-draft"}},
        context=UserContext(user_id="u1"),
    )
    assert "__interrupt__" not in out
    sup_tools = [m.name for m in out["messages"] if isinstance(m, ToolMessage)]
    assert sup_tools == ["ask_comms_escalation_agent"]
    final = str(out["messages"][-1].content)
    assert "DRAFT ONLY" in final and "NOT SENT" in final
    assert "300,000" in final and "2027-01-15" in final


def test_installment_lookup_by_customer_name_multihop() -> None:
    assert "300,000" in run_agent("Ali ki next installment kitni hai?", thread_id="t-ali-inst")


def test_send_reply_still_pauses_for_human_approval() -> None:
    agent = build_agent()
    out = agent.invoke(
        {"messages": [("user",
                       "Send reply to CU-101 subject Installment body PKR 300,000 is due on 2027-01-15.")]},
        config={"configurable": {"thread_id": "t-send-hitl"}},
        context=UserContext(user_id="u1"),
    )
    assert "__interrupt__" in out
    assert out["__interrupt__"][0].value["action_requests"][0]["name"] == "send_customer_reply"


def test_as_tool_propagates_user_context() -> None:
    seen: dict = {}

    class ProbeAgent:
        def invoke(self, state, context=None, **kwargs):
            seen["context"] = context
            seen["question"] = state["messages"][-1][1]
            return {"messages": [AIMessage(content=f"subagent saw {context.user_id}")]}

    class OneCallModel(FakeModel):
        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            last = messages[-1]
            msg = (
                AIMessage(content=f"FINAL: {last.content}")
                if isinstance(last, ToolMessage) else
                AIMessage(content="", tool_calls=[{
                    "name": "ask_probe", "args": {"question": "ping"}, "id": "call_p1",
                }])
            )
            from langchain_core.outputs import ChatGeneration, ChatResult
            return ChatResult(generations=[ChatGeneration(message=msg)])

    probe_tool = as_tool(ProbeAgent(), "ask_probe", "Probe tool for context propagation test")
    sup = create_agent(
        OneCallModel(),
        tools=[probe_tool],
        context_schema=UserContext,
        checkpointer=InMemorySaver(),
    )
    out = sup.invoke(
        {"messages": [("user", "test context")]},
        config={"configurable": {"thread_id": "ctx-prop-1"}},
        context=UserContext(user_id="staff-786", name="Staff Agent"),
    )
    assert seen["context"] == UserContext(user_id="staff-786", name="Staff Agent")
    assert seen["question"] == "ping"
    assert "subagent saw staff-786" in str(out["messages"][-1].content)
