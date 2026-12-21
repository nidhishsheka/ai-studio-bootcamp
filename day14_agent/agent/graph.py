"""Day 14: a LangGraph tool-calling agent with a human-approval interrupt and a step cap.

    START -> agent --(tool calls?)--> tools -> agent -> ... -> END
                   \--(no tool calls, or step cap hit)--> END

State = the message list + a step counter. The checkpointer saves state after every node,
which is what lets the graph pause at interrupt() and resume later with Command(resume=...).
"""

import json
import operator
import os
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from agent.tools import FUNCTIONS, NEEDS_APPROVAL, TOOL_SCHEMAS

MAX_STEPS = int(os.getenv("AGENT_MAX_STEPS", "6"))
SYSTEM = """You are a service-desk assistant for hospital biomedical engineers.
Use rag_search for anything about equipment procedures and cite the manual and page you used.
Use ticket_lookup for existing tickets and calculator for any arithmetic.
Only call create_service_ticket when the user asks for a ticket; a human approves it first.
If the tools don't give you the answer, say you don't know. Keep answers short."""


class AgentState(TypedDict):
    messages: Annotated[list[dict], operator.add]  # operator.add = nodes APPEND messages, never overwrite
    steps: int


def _blocks(content) -> list[dict]:
    """Turn SDK content blocks into plain dicts so the state can be saved by the checkpointer."""
    out = []
    for b in content:
        b = b if isinstance(b, dict) else b.model_dump()
        out.append({k: v for k, v in b.items() if k in ("type", "text", "id", "name", "input")})
    return out


def build_graph(client, model: str | None = None, checkpointer=None):
    model = model or os.getenv("LLM_MODEL", "claude-haiku-5-5")

    def agent_node(state: AgentState) -> dict:
        resp = client.messages.create(model=model, max_tokens=800, temperature=0, system=SYSTEM,
                                      tools=TOOL_SCHEMAS, messages=state["messages"])
        return {"messages": [{"role": "assistant", "content": _blocks(resp.content)}], "steps": state["steps"] + 1}

    def tools_node(state: AgentState) -> dict:
        results = []
        for call in [b for b in state["messages"][-1]["content"] if b["type"] == "tool_use"]:
            name, args = call["name"], call["input"]
            if name in NEEDS_APPROVAL:
                # Pauses the whole graph here. The caller sees the payload and resumes with
                # Command(resume={"approved": True/False}); that value is what interrupt() returns.
                decision = interrupt({"action": name, "args": args})
                if not decision.get("approved"):
                    results.append({"type": "tool_result", "tool_use_id": call["id"], "is_error": True,
                                    "content": "A human reviewer rejected this ticket. Do not retry; tell the user."})
                    continue
            try:
                out = FUNCTIONS[name](**args)
                results.append({"type": "tool_result", "tool_use_id": call["id"],
                                "content": json.dumps(out, default=str)[:4000]})
            except Exception as e:  # a tool error goes back to the model instead of crashing the graph
                results.append({"type": "tool_result", "tool_use_id": call["id"], "is_error": True,
                                "content": f"{type(e).__name__}: {e}"})
        return {"messages": [{"role": "user", "content": results}]}

    def stop_node(state: AgentState) -> dict:
        return {"messages": [{"role": "assistant", "content": [{"type": "text", "text":
                f"I stopped after {MAX_STEPS} steps without a final answer. Please rephrase or narrow the question."}]}]}

    def route(state: AgentState) -> str:
        has_calls = any(b["type"] == "tool_use" for b in state["messages"][-1]["content"])
        if not has_calls:
            return END
        return "stop" if state["steps"] >= MAX_STEPS else "tools"

    g = StateGraph(AgentState)
    g.add_node("agent", agent_node)
    g.add_node("tools", tools_node)
    g.add_node("stop", stop_node)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", route, {"tools": "tools", "stop": "stop", END: END})
    g.add_edge("tools", "agent")
    g.add_edge("stop", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())


def final_text(state: dict) -> str:
    last = state["messages"][-1]
    return " ".join(b.get("text", "") for b in last["content"] if b.get("type") == "text").strip()


def tools_used(state: dict) -> list[str]:
    return [b["name"] for m in state["messages"] if m["role"] == "assistant"
            for b in m["content"] if b["type"] == "tool_use"]
