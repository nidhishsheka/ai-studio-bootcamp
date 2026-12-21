"""Run the 10 test conversations against the real model and write conversations_results.md.

Usage: python day14_agent/run_conversations.py
Pass = every expected tool was called AND every must_contain phrase appears in the final answer.
"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from dotenv import load_dotenv  # noqa: E402

from agent.graph import build_graph, final_text, tools_used  # noqa: E402
from agent.tools import NEW_TICKETS  # noqa: E402
from run_agent import run  # noqa: E402

load_dotenv()

if not os.getenv("ANTHROPIC_API_KEY"):
    sys.exit("ANTHROPIC_API_KEY missing in .env")
import anthropic  # noqa: E402

NEW_TICKETS.unlink(missing_ok=True)  # start from the Day 2 tickets only, so new ids are predictable
graph = build_graph(anthropic.Anthropic())
convs = json.loads((HERE / "data" / "conversations.json").read_text())
rows, passed = [], 0
for c in convs:
    state = run(graph, c["question"], approve=c.get("approve", False))
    used, answer = tools_used(state), final_text(state)
    ok_tools = all(t in used for t in c["expect_tools"])
    ok_text = all(p.lower() in answer.lower() for p in c["must_contain"])
    ok = ok_tools and ok_text
    passed += ok
    rows.append(f"| {c['id']} | {c['question'][:60]} | {', '.join(used)} | {state['steps']} | "
                f"{'PASS' if ok else 'FAIL'}{'' if ok_tools else ' (tools)'}{'' if ok_text else ' (answer)'} |")
    print(rows[-1])

out = HERE / "conversations_results.md"
out.write_text("# Day 14 — 10 test conversations\n\n| # | Question | Tools used | Steps | Result |\n"
               "|---|---|---|---|---|\n" + "\n".join(rows) + f"\n\n**{passed}/{len(convs)} passed.**\n")
print(f"\n{passed}/{len(convs)} passed → {out}")
