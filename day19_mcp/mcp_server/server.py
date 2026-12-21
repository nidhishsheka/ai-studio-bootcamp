"""Day 19: MCP server exposing the manual search and ticket creation to any MCP host
(Claude Desktop, Claude Code, MCP Inspector, or our own agent).

Run (stdio):     python day19_mcp/mcp_server/server.py
Inspect:         npx @modelcontextprotocol/inspector .venv/bin/python day19_mcp/mcp_server/server.py

Tools vs resources:
  tools     = actions the model decides to call, with arguments (search, create a ticket)
  resources = read-only data the host can attach as context by URI (the manual list, open tickets)
"""

import sys
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "day14_agent")]

from mcp.server.mcpserver import AcceptedElicitation, Context, Elicit, ElicitationResult, MCPServer, Resolve  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402

from agent import tools as t  # noqa: E402  (reuse the Day 14 tool functions: one implementation, two front doors)

server = MCPServer(
    "amc-service-desk",
    instructions="Service-desk tools for hospital biomedical equipment (AeroVent V300 ventilator, "
                 "FlowSure P20 infusion pump, VitalView M8 monitor). Search the manuals before answering "
                 "procedure questions and cite manual + page. Check open tickets before creating one.",
)


@server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
def search_manuals(query: str, k: int = 3) -> list[dict]:
    """Search the equipment service manuals (alarms, calibration, maintenance, parts, cleaning).
    Returns the top excerpts with manual, page and section so the answer can cite them.
    Works with English, Tamil and Tanglish queries."""
    return t.rag_search(query, k=max(1, min(k, 5)))


class Confirm(BaseModel):
    confirm: bool = Field(description="Create this ticket?")


def ask_to_confirm(hospital: str, equipment: str, issue: str, priority: str) -> Elicit[Confirm]:
    """Resolver: runs before the tool body and asks the human (through the host app) to confirm.
    The SDK sends it the right way for the client's protocol version (a mid-call request on older
    clients, an "input required" round trip on newer ones). If the client cannot ask a human at all,
    the call fails instead of creating a ticket nobody approved."""
    return Elicit(f"Create this ticket?\n{priority.upper()} ticket for {equipment} at {hospital}: {issue}", Confirm)


@server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False))
async def create_service_ticket(hospital: str, equipment: str, issue: str,
                                priority: Literal["low", "medium", "high", "critical"],
                                decision: Annotated[ElicitationResult[Confirm], Resolve(ask_to_confirm)],
                                ctx: Context) -> dict:
    """Create a new service ticket. Check existing open tickets first (resource tickets://open) to avoid
    duplicates. The user is asked to confirm before anything is created."""
    if not (isinstance(decision, AcceptedElicitation) and decision.data.confirm):
        return {"created": False, "reason": "the user did not confirm"}
    if not hospital.strip() or len(issue.strip()) < 5:
        return {"created": False, "reason": "hospital and a meaningful issue description are required"}
    ticket = t.create_service_ticket(hospital, equipment, issue, priority)
    return {"created": True, "ticket": ticket}


@server.resource("manuals://list", mime_type="application/json")
def list_manuals() -> list[dict]:
    """The manuals available to search, with their sections."""
    from ingest import load_elements
    out: dict[str, set] = {}
    for e in load_elements():
        out.setdefault(e.source, set()).add(e.section)
    return [{"manual": m, "sections": sorted(s)} for m, s in sorted(out.items())]


@server.resource("tickets://open", mime_type="application/json")
def open_tickets() -> list[dict]:
    """Open and in-progress service tickets."""
    return t.ticket_lookup(status="open") + t.ticket_lookup(status="in_progress")


if __name__ == "__main__":
    server.run("stdio")
