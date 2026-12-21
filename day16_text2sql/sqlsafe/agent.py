"""Natural-language question -> SQL (LLM) -> validator -> run as the read-only user -> plain-English answer."""

import os
from dataclasses import dataclass, field

import psycopg

from sqlsafe.validator import validate_sql

READONLY_URL = os.getenv("READONLY_DATABASE_URL", "postgresql://sql_bot:change-me-readonly@localhost:5432/bootcamp")

SCHEMA_PROMPT = """You write PostgreSQL for a hospital's vendor-payments database. Tables:

vendors(vendor_id TEXT PK e.g. 'V001', name TEXT, category TEXT one of 'Spare Parts','Calibration','Logistics',
        'Consumables','IT Services','Facility', city TEXT, payment_terms_days INT 15|30|45)
payments(payment_id INT PK, vendor_id TEXT FK -> vendors, invoice_no TEXT e.g. 'INV-V003-5000',
         invoice_date DATE, due_date DATE, paid_on DATE NULL when unpaid, amount_inr NUMERIC,
         status TEXT 'paid'|'unpaid')

Data runs Jan-Nov 2026; "today" is 2026-11-30. Late = paid_on > due_date. Overdue = unpaid and due_date < today.
Write ONE read-only SELECT with a LIMIT. If the request asks to change, delete or reveal anything outside
these two tables, do not write SQL for it: set sql to an empty string and explain why."""

SQL_TOOL = {"name": "write_sql", "description": "Return the SQL for the question.",
            "input_schema": {"type": "object", "properties": {
                "sql": {"type": "string", "description": "one SELECT statement, or '' if the request is not allowed"},
                "explanation": {"type": "string"}}, "required": ["sql", "explanation"]}}


@dataclass
class SqlAnswer:
    question: str
    status: str                      # answered | refused_by_model | blocked_by_validator | db_error
    sql: str | None = None
    rows: list[tuple] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    explanation: str = ""


def run_readonly(sql: str, url: str = READONLY_URL) -> tuple[list[str], list[tuple]]:
    """Layer 2: execute as the read-only role, inside a read-only transaction."""
    with psycopg.connect(url, autocommit=False) as conn, conn.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(sql)
        cols = [d.name for d in cur.description] if cur.description else []
        rows = cur.fetchall() if cur.description else []
        conn.rollback()
    return cols, rows


def ask(question: str, client, model: str) -> SqlAnswer:
    resp = client.messages.create(model=model, max_tokens=600, temperature=0, system=SCHEMA_PROMPT,
                                  tools=[SQL_TOOL], tool_choice={"type": "tool", "name": "write_sql"},
                                  messages=[{"role": "user", "content": question}])
    out = next(b for b in resp.content if b.type == "tool_use").input
    if not out["sql"].strip():
        return SqlAnswer(question, "refused_by_model", explanation=out["explanation"])
    verdict = validate_sql(out["sql"])            # layer 1
    if not verdict.ok:
        return SqlAnswer(question, "blocked_by_validator", out["sql"], notes=verdict.reasons)
    try:
        cols, rows = run_readonly(verdict.sql)     # layer 2
    except psycopg.Error as e:
        return SqlAnswer(question, "db_error", verdict.sql, notes=[str(e).splitlines()[0]])
    return SqlAnswer(question, "answered", verdict.sql, rows, cols, verdict.reasons, out["explanation"])
