"""Chat with the agent in the terminal, printing a state trace of every step.

Usage: python day14_agent/run_agent.py "Is there an open ticket for City Care Hospital?"
"""

import json
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dotenv import load_dotenv  # noqa: E402
from langgraph.types import Command  # noqa: E402

from agent.graph import build_graph, final_text  # noqa: E402

load_dotenv()


def print_trace(state: dict, start: int) -> None:
    for m in state["messages"][start:]:
        for b in m["content"]:
            if b["type"] == "tool_use":
                print(f"  [agent → tool] {b['name']}({json.dumps(b['input'], ensure_ascii=False)})")
            elif b["type"] == "tool_result":
                print(f"  [tool → agent] {'ERROR ' if b.get('is_error') else ''}{str(b['content'])[:120]}…")


def run(graph, question: str, approve=None) -> dict:
    """approve: None = ask in the terminal; True/False = answer interrupts automatically (for scripts)."""
    cfg = {"configurable": {"thread_id": uuid.uuid4().hex}}
    state = graph.invoke({"messages": [{"role": "user", "content": question}], "steps": 0}, cfg)
    while "__interrupt__" in state:  # the graph paused for human approval
        req = state["__interrupt__"][0].value
        print(f"\n  APPROVAL NEEDED: {req['action']} {json.dumps(req['args'], ensure_ascii=False)}")
        ok = approve if approve is not None else input("  approve? [y/N] ").strip().lower() == "y"
        state = graph.invoke(Command(resume={"approved": ok}), cfg)
    return state


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('usage: python day14_agent/run_agent.py "question"')
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY missing in .env")
    import anthropic
    graph = build_graph(anthropic.Anthropic())
    state = run(graph, sys.argv[1])
    print_trace(state, 0)
    print(f"\nsteps: {state['steps']}\n\n{final_text(state)}")
