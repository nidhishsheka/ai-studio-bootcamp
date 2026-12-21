"""Connect an agent to the MCP server over stdio (the server runs as a subprocess, like in Claude Desktop).

Usage:
    python day19_mcp/mcp_agent.py --list                         # no key: list tools, run one search
    python day19_mcp/mcp_agent.py "Ventilator O2 supply fail, what first? Then raise a critical ticket for City Care."

The agent never imports our tool code: it only sees what the server advertises (names, descriptions,
JSON schemas). Any MCP server could be plugged in the same way.
"""

import json
import os
import sys
from pathlib import Path

import anyio
from dotenv import load_dotenv
from mcp import StdioServerParameters
from mcp.client.client import Client
from mcp.types import ElicitResult

HERE = Path(__file__).resolve().parent
load_dotenv()
SERVER = StdioServerParameters(command=sys.executable, args=[str(HERE / "mcp_server" / "server.py")])


async def confirm_in_terminal(context, params):
    print(f"\n  SERVER ASKS: {params.message}")
    ok = input("  confirm? [y/N] ").strip().lower() == "y"
    return ElicitResult(action="accept", content={"confirm": ok})


def as_text(result) -> str:
    if result.structured_content is not None:
        return json.dumps(result.structured_content, ensure_ascii=False)[:4000]
    return "\n".join(getattr(c, "text", "") for c in result.content)[:4000]


async def list_only() -> None:
    async with Client(SERVER) as c:
        for t in (await c.list_tools()).tools:
            print(f"- {t.name}: {t.description.splitlines()[0]}")
        print("\nsearch_manuals('O2 supply fail') ->", as_text(await c.call_tool("search_manuals", {"query": "O2 supply fail", "k": 1}))[:300])


async def chat(question: str) -> None:
    import anthropic
    client, model = anthropic.Anthropic(), os.getenv("LLM_MODEL", "claude-haiku-5-5")
    async with Client(SERVER, elicitation_callback=confirm_in_terminal) as mcp:
        tools = [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
                 for t in (await mcp.list_tools()).tools]
        messages = [{"role": "user", "content": question}]
        for _ in range(6):  # step cap, as on Day 14
            resp = client.messages.create(model=model, max_tokens=800, tools=tools, messages=messages)
            messages.append({"role": "assistant", "content": resp.content})
            calls = [b for b in resp.content if b.type == "tool_use"]
            if not calls:
                print("\n" + "".join(b.text for b in resp.content if b.type == "text"))
                return
            results = []
            for call in calls:
                print(f"  [mcp] {call.name}({json.dumps(call.input, ensure_ascii=False)})")
                try:
                    out = await mcp.call_tool(call.name, call.input)
                    results.append({"type": "tool_result", "tool_use_id": call.id, "content": as_text(out),
                                    "is_error": bool(out.is_error)})
                except Exception as e:
                    results.append({"type": "tool_result", "tool_use_id": call.id, "content": str(e), "is_error": True})
            messages.append({"role": "user", "content": results})
        print("stopped: step cap reached")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--list":
        anyio.run(list_only)
    elif len(sys.argv) > 1:
        if not os.getenv("ANTHROPIC_API_KEY"):
            sys.exit("ANTHROPIC_API_KEY missing in .env (or use --list)")
        anyio.run(chat, sys.argv[1])
    else:
        sys.exit(__doc__)
