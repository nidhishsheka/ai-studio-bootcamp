"""Run every query in queries.sql and print results; then compare EXPLAIN before/after an index.

Usage: python day03_sql/run_queries.py > day03_sql/results.txt
"""

import os
import re
from pathlib import Path

import psycopg
from dotenv import load_dotenv

HERE = Path(__file__).parent
load_dotenv()
DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/bootcamp")

sql = (HERE / "queries.sql").read_text()
# Split on the "-- Qn." comment headers so each query keeps its title.
blocks = re.split(r"\n(?=-- Q\d+\.)", sql)
queries = [b.strip() for b in blocks if b.strip().startswith("-- Q")]

with psycopg.connect(DB_URL) as conn, conn.cursor() as cur:
    for q in queries:
        title = q.splitlines()[0]
        cur.execute(q)
        cols = [d.name for d in cur.description]
        rows = cur.fetchall()
        print(f"\n{title}  ({len(rows)} rows)")
        print(" | ".join(cols))
        for r in rows[:12]:
            print(" | ".join(str(x) for x in r))
        if len(rows) > 12:
            print(f"... {len(rows) - 12} more")

    # Index experiment: lookups by vendor + invoice_no (what duplicate checks need)
    probe = "EXPLAIN ANALYZE SELECT * FROM payments WHERE vendor_id = 'V003' AND invoice_no = 'INV-V003-5000'"
    cur.execute("DROP INDEX IF EXISTS idx_payments_vendor_invoice")
    cur.execute(probe)
    before = [r[0] for r in cur.fetchall()]
    cur.execute("CREATE INDEX idx_payments_vendor_invoice ON payments (vendor_id, invoice_no)")
    cur.execute("ANALYZE payments")
    cur.execute("SET enable_seqscan = off")  # table is tiny; force planner to show the index path
    cur.execute(probe)
    after = [r[0] for r in cur.fetchall()]
    print("\nEXPLAIN before index:\n  " + "\n  ".join(before))
    print("EXPLAIN after index:\n  " + "\n  ".join(after))
