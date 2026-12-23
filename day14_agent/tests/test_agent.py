"""The graph is tested with a scripted fake model: each call returns the next canned response.
This tests the wiring (tool loop, interrupt, step cap), not the model's judgement."""

import json
import uuid
from types import SimpleNamespace

import pytest
from langgraph.types import Command

import agent.graph as graph_mod
import agent.tools as tools
from agent.graph import build_graph, final_text, tools_used


def tool_use(name, args, id="t1"):
    return [SimpleNamespace(model_dump=lambda: {"type": "tool_use", "id": id, "name": name, "input": args})]


def text(t):
    return [SimpleNamespace(model_dump=lambda: {"type": "text", "text": t})]


class ScriptedModel:
    def __init__(self, *responses, repeat_last=False):
        self.responses, self.repeat_last, self.calls = list(responses), repeat_last, []
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        content = self.responses[0] if (self.repeat_last and len(self.responses) == 1) else self.responses.pop(0)
        return SimpleNamespace(content=content)


@pytest.fixture(autouse=True)
def temp_ticket_store(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "NEW_TICKETS", tmp_path / "created.json")


def start(graph, q="hi"):
    cfg = {"configurable": {"thread_id": uuid.uuid4().hex}}
    return graph.invoke({"messages": [{"role": "user", "content": q}], "steps": 0}, cfg), cfg


def test_tool_loop_then_answer():
    model = ScriptedModel(tool_use("ticket_lookup", {"ticket_id": "TKT-0002"}), text("TKT-0002 is in_progress."))
    state, _ = start(build_graph(model))
    assert tools_used(state) == ["ticket_lookup"] and state["steps"] == 2
    result = state["messages"][2]["content"][0]
    assert result["type"] == "tool_result" and "in_progress" in result["content"]
    assert final_text(state) == "TKT-0002 is in_progress."
    assert model.calls[0]["tools"][0]["name"] == "rag_search"  # tool schemas are sent to the model


ARGS = {"hospital": "Lakeside General", "equipment": "Infusion Pump", "issue": "Door latch broken", "priority": "high"}


def test_ticket_needs_approval_and_is_created_when_approved():
    g = build_graph(ScriptedModel(tool_use("create_service_ticket", ARGS), text("Created TKT-0016.")))
    state, cfg = start(g)
    assert state["__interrupt__"][0].value == {"action": "create_service_ticket", "args": ARGS}
    assert not tools.NEW_TICKETS.exists()  # nothing created while waiting for the human
    state = g.invoke(Command(resume={"approved": True}), cfg)
    created = json.loads(tools.NEW_TICKETS.read_text())
    # valid tickets stop at TKT-0008, but the CSV's rejected rows use ids up to TKT-0015
    assert created[0]["ticket_id"] == "TKT-0016"
    assert final_text(state) == "Created TKT-0016."


def test_rejected_ticket_is_not_created():
    model = ScriptedModel(tool_use("create_service_ticket", ARGS), text("The reviewer rejected it."))
    g = build_graph(model)
    _, cfg = start(g)
    g.invoke(Command(resume={"approved": False}), cfg)
    assert not tools.NEW_TICKETS.exists()
    sent_back = model.calls[1]["messages"][-1]["content"][0]
    assert sent_back["is_error"] and "rejected" in sent_back["content"]


def test_step_cap_stops_a_looping_agent(monkeypatch):
    monkeypatch.setattr(graph_mod, "MAX_STEPS", 3)
    model = ScriptedModel(tool_use("calculator", {"expression": "1+1"}), repeat_last=True)
    state, _ = start(build_graph(model))
    assert state["steps"] == 3 and len(model.calls) == 3
    assert "stopped after 3 steps" in final_text(state)


def test_tool_error_goes_back_to_the_model():
    model = ScriptedModel(tool_use("calculator", {"expression": "__import__('os')"}), text("Sorry."))
    start(build_graph(model))
    err = model.calls[1]["messages"][-1]["content"][0]
    assert err["is_error"] and "not allowed" in err["content"]


def test_calculator():
    assert tools.calculator("(103.5 - 100) / 100 * 100") == 3.5
    assert tools.calculator("-2 ** 2") == -4
    for bad in ["__import__('os').system('ls')", "open('x')", "9 ** 9999", "a + 1"]:
        with pytest.raises(ValueError):
            tools.calculator(bad)


def test_ticket_lookup_filters_and_skips_invalid_rows():
    assert [t["ticket_id"] for t in tools.ticket_lookup(hospital="green valley", status="open")] == ["TKT-0003"]
    ids = {t["ticket_id"] for t in tools.ticket_lookup()}
    assert "TKT-0009" not in ids and "TKT-12" not in ids  # rejected by the Day 2 validator
    assert tools.ticket_lookup(ticket_id="tkt-0002")[0]["status"] == "in_progress"
