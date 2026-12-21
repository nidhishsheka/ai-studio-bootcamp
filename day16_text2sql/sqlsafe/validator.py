"""Validate LLM-generated SQL before it runs. Layer 1 of 2 (layer 2 = the read-only database role).

Rules:
  - exactly one statement, and it must be a SELECT (a UNION of SELECTs is fine)
  - only allow-listed tables; no system catalogs (pg_*, information_schema)
  - no dangerous functions (pg_sleep, pg_read_file, dblink, ...)
  - LIMIT enforced: missing -> LIMIT 100 is added; larger than 100 -> capped at 100

We parse the SQL into a syntax tree with sqlglot instead of searching the text for words like
"DROP": text checks are easy to fool ("dr/**/op") and also block innocent columns like "dropped_on".
"""

from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp

ALLOWED_TABLES = {"vendors", "payments"}
MAX_LIMIT = 100
BLOCKED_FUNCTIONS = {"pg_sleep", "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "pg_stat_file",
                     "dblink", "lo_import", "lo_export", "pg_terminate_backend", "pg_cancel_backend",
                     "set_config", "current_setting", "version"}
WRITE_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Merge,
               exp.TruncateTable, exp.Grant, exp.Command, exp.Copy, exp.Into)


@dataclass
class Verdict:
    ok: bool
    sql: str | None = None          # the (possibly rewritten) SQL that may run
    reasons: list[str] = field(default_factory=list)


def validate_sql(sql: str) -> Verdict:
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except sqlglot.errors.ParseError as e:
        return Verdict(False, reasons=[f"could not parse SQL: {str(e).splitlines()[0]}"])
    if len(statements) != 1:
        return Verdict(False, reasons=[f"expected exactly 1 statement, got {len(statements)}"])
    tree = statements[0]

    reasons = []
    if not isinstance(tree, (exp.Select, exp.Union)):
        reasons.append(f"only SELECT is allowed, got {type(tree).__name__.upper()}")
    for node in tree.find_all(*WRITE_NODES):
        reasons.append(f"write/DDL operation not allowed: {type(node).__name__.upper()}")

    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        name, schema = t.name.lower(), (t.db or "").lower()
        if name in cte_names and not schema:
            continue  # a WITH-query name, not a real table
        if schema in ("pg_catalog", "information_schema") or name.startswith("pg_"):
            reasons.append(f"system catalog not allowed: {t.sql()}")
        elif name not in ALLOWED_TABLES or schema not in ("", "public"):
            reasons.append(f"table not in allow-list: {t.sql()}")

    for f in tree.find_all(exp.Func):
        fname = (f.name if isinstance(f, exp.Anonymous) else f.sql_name()).lower()
        if fname in BLOCKED_FUNCTIONS:
            reasons.append(f"function not allowed: {fname}")

    if reasons:
        return Verdict(False, reasons=sorted(set(reasons)))

    limit = tree.args.get("limit")
    if limit is None:
        tree = tree.limit(MAX_LIMIT)
        reasons.append(f"LIMIT {MAX_LIMIT} added")
    else:
        try:
            n = int(limit.expression.name)
        except (AttributeError, ValueError):
            return Verdict(False, reasons=["LIMIT must be a plain number"])
        if n > MAX_LIMIT:
            tree = tree.limit(MAX_LIMIT)
            reasons.append(f"LIMIT {n} capped to {MAX_LIMIT}")
    return Verdict(True, tree.sql(dialect="postgres"), reasons)
