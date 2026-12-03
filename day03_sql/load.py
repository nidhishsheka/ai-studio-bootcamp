"""Explore the CSVs with pandas, then load them into Postgres.

Usage: python day03_sql/load.py   (reads DATABASE_URL from .env)
"""

import os
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv

HERE = Path(__file__).parent
load_dotenv()
DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/bootcamp")

vendors = pd.read_csv(HERE / "data" / "vendors.csv")
payments = pd.read_csv(HERE / "data" / "payments.csv", parse_dates=["invoice_date", "due_date", "paid_on"])

# --- quick exploration -------------------------------------------------------
print("payments shape:", payments.shape)
print("nulls per column:\n", payments.isna().sum()[lambda s: s > 0])
print("dtypes:\n", payments.dtypes)
spend = (payments.merge(vendors, on="vendor_id")
         .groupby("category")["amount_inr"].sum().sort_values(ascending=False))
print("spend by category (pandas):\n", spend.round(0))

# --- load into Postgres ------------------------------------------------------
with psycopg.connect(DB_URL) as conn, conn.cursor() as cur:
    cur.execute((HERE / "schema.sql").read_text())
    for table, df in [("vendors", vendors), ("payments", payments)]:
        cols = ", ".join(df.columns)
        with cur.copy(f"COPY {table} ({cols}) FROM STDIN") as copy:
            for row in df.itertuples(index=False):
                copy.write_row([None if pd.isna(x) else (x.date() if hasattr(x, "date") else x) for x in row])
    cur.execute("SELECT (SELECT count(*) FROM vendors), (SELECT count(*) FROM payments)")
    print("rows in Postgres (vendors, payments):", cur.fetchone())
