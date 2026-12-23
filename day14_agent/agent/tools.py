"""The agent's tools: plain Python functions + the JSON schemas the LLM sees.

Good tool descriptions matter as much as the code: the model picks a tool by reading them.
"""

import ast
import json
import operator
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "day02_tickets"), str(ROOT / "day08_ingestion"), str(ROOT / "day09_retrieval")]

from tickets import load_tickets  # noqa: E402

TICKETS_CSV = ROOT / "day02_tickets" / "data" / "tickets.csv"
NEW_TICKETS = Path(__file__).resolve().parent.parent / "data" / "created_tickets.json"

# ------------------------------------------------------------------ rag_search
_retriever = None


def _get_retriever():
    global _retriever
    if _retriever is None:  # built on first use: embedding the manuals takes a few seconds
        from hybrid import HybridRetriever
        from ingest import chunk, load_elements
        _retriever = HybridRetriever(chunk(load_elements(), "heading"))
    return _retriever


def rag_search(query: str, k: int = 3) -> list[dict]:
    hits = _get_retriever().search(query, k=k, mode="hybrid", expand=True)
    return [{"manual": h.chunk.source, "page": h.chunk.page, "section": h.chunk.section,
             "text": h.chunk.text[:600]} for h in hits]


# ------------------------------------------------------------------ ticket_lookup
def ticket_lookup(ticket_id: str | None = None, hospital: str | None = None, status: str | None = None) -> list[dict]:
    """Search the validated service tickets (Day 2 loader: invalid rows are never returned)."""
    rows = [t.model_dump(mode="json") for t in load_tickets(TICKETS_CSV).valid]
    if NEW_TICKETS.exists():
        rows += json.loads(NEW_TICKETS.read_text())
    if ticket_id:
        rows = [r for r in rows if r["ticket_id"].lower() == ticket_id.lower()]
    if hospital:
        rows = [r for r in rows if hospital.lower() in r["hospital"].lower()]
    if status:
        rows = [r for r in rows if r["status"] == status.lower()]
    return rows[:10]


# ------------------------------------------------------------------ calculator
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Mod: operator.mod}


def calculator(expression: str) -> float:
    """Safe arithmetic. Never eval(): eval("__import__('os').system('rm -rf ~')") would run.
    We parse the expression into a tree and only allow numbers and + - * / ** % ( )."""
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            if isinstance(node.op, ast.Pow) and abs(ev(node.right)) > 100:
                raise ValueError("exponent too large")
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError(f"not allowed in calculator: {ast.dump(node)[:40]}")
    if len(expression) > 200:
        raise ValueError("expression too long")
    return round(float(ev(ast.parse(expression, mode="eval"))), 6)


# ------------------------------------------------------------------ create_service_ticket (needs approval)
def create_service_ticket(hospital: str, equipment: str, issue: str, priority: str) -> dict:
    import csv
    import re
    existing = json.loads(NEW_TICKETS.read_text()) if NEW_TICKETS.exists() else []
    # Use EVERY id in the CSV, including rows the validator rejected (e.g. TKT-0009 has a blank hospital):
    # those ids are still taken, so reusing one would make two different tickets share an id.
    raw_ids = [row["ticket_id"] for row in csv.DictReader(open(TICKETS_CSV, encoding="utf-8"))]
    nums = [int(m.group()) for t in raw_ids + [r["ticket_id"] for r in existing] if (m := re.search(r"\d+", t))]
    next_no = max(nums) + 1
    ticket = {"ticket_id": f"TKT-{next_no:04d}", "hospital": hospital, "equipment": equipment,
              "issue": issue, "priority": priority, "status": "open"}
    NEW_TICKETS.parent.mkdir(exist_ok=True)
    NEW_TICKETS.write_text(json.dumps(existing + [ticket], indent=2))
    return ticket


FUNCTIONS = {"rag_search": rag_search, "ticket_lookup": ticket_lookup, "calculator": calculator,
             "create_service_ticket": create_service_ticket}
NEEDS_APPROVAL = {"create_service_ticket"}

TOOL_SCHEMAS = [
    {"name": "rag_search",
     "description": "Search the service manuals (AeroVent V300 ventilator, FlowSure P20 infusion pump, VitalView M8 "
                    "monitor). Use for any question about alarms, maintenance, parts, calibration or procedures. "
                    "Returns excerpts with manual, page and section to cite.",
     "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "ticket_lookup",
     "description": "Look up existing service tickets by ticket id (TKT-0001), hospital name and/or status "
                    "(open, in_progress, closed). Use before creating a ticket to avoid duplicates.",
     "input_schema": {"type": "object", "properties": {
         "ticket_id": {"type": "string"}, "hospital": {"type": "string"},
         "status": {"type": "string", "enum": ["open", "in_progress", "closed"]}}}},
    {"name": "calculator",
     "description": "Evaluate an arithmetic expression, e.g. '1200 * 0.18' or '(105 - 100) / 100 * 100'. "
                    "Use for any maths instead of calculating in your head.",
     "input_schema": {"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]}},
    {"name": "create_service_ticket",
     "description": "Create a new service ticket. A human must approve it before it is created. "
                    "Only call this when the user asks to raise or log a ticket.",
     "input_schema": {"type": "object", "properties": {
         "hospital": {"type": "string"}, "equipment": {"type": "string"}, "issue": {"type": "string"},
         "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"]}},
         "required": ["hospital", "equipment", "issue", "priority"]}},
]
