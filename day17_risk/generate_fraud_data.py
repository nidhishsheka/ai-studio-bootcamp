"""Build a labelled fraud dataset from the Day 3 payments (synthetic, seed 17).

Adds bank_account to every payment (each vendor normally uses one account) and an is_fraud label.
Seeded fraud patterns (is_fraud = 1):
  duplicate      : the 8 duplicate payments already planted on Day 3
  bank_change    : 5 large payments to an account the vendor has never used
  split_invoice  : 5 round amounts just under the Rs 1,00,000 approval limit, same vendor, days apart
  rushed_payment : 4 large payments made the same day as the invoice, far faster than terms
                   (NO rule targets this one: it tests whether the ML catches what rules miss)
"""

import random
from datetime import timedelta
from pathlib import Path

import pandas as pd

random.seed(17)
HERE = Path(__file__).resolve().parent
DAY3 = HERE.parent / "day03_sql" / "data"

vendors = pd.read_csv(DAY3 / "vendors.csv")
pay = pd.read_csv(DAY3 / "payments.csv", parse_dates=["invoice_date", "due_date", "paid_on"])
pay = pay[pay["status"] == "paid"].copy()          # risk scoring is about money that went out
usual = {v: f"ACC{random.randint(10**9, 10**10 - 1)}" for v in vendors["vendor_id"]}
pay["bank_account"] = pay["vendor_id"].map(usual)
pay["is_fraud"] = 0
pay["fraud_type"] = ""

dup_mask = pay["payment_id"] > 600                  # Day 3 appended its 8 duplicates after id 600
pay.loc[dup_mask, ["is_fraud", "fraud_type"]] = [1, "duplicate"]

next_id = int(pay["payment_id"].max()) + 1
new_rows = []
clean = pay[pay["is_fraud"] == 0]

for _, r in clean.sample(5, random_state=1).iterrows():                     # bank account change
    pay.loc[pay["payment_id"] == r["payment_id"], ["bank_account", "is_fraud", "fraud_type"]] = \
        [f"ACC{random.randint(10**9, 10**10 - 1)}", 1, "bank_change"]
    pay.loc[pay["payment_id"] == r["payment_id"], "amount_inr"] = round(r["amount_inr"] * 3, 2)

target = vendors.sample(1, random_state=3).iloc[0]                          # split invoices under limit
base = pd.Timestamp("2026-09-01")
for i in range(5):
    d = base + timedelta(days=2 * i)
    new_rows.append({"payment_id": next_id, "vendor_id": target["vendor_id"],
                     "invoice_no": f"INV-{target['vendor_id']}-{9000 + i}", "invoice_date": d,
                     "due_date": d + timedelta(days=int(target["payment_terms_days"])), "paid_on": d + timedelta(days=3),
                     "amount_inr": float(random.choice([95000, 98000, 99000, 99500])), "status": "paid",
                     "bank_account": usual[target["vendor_id"]], "is_fraud": 1, "fraud_type": "split_invoice"})
    next_id += 1

for _, r in clean.sample(4, random_state=7).iterrows():                     # rushed (no rule for this)
    m = pay["payment_id"] == r["payment_id"]
    pay.loc[m, "paid_on"] = r["invoice_date"]
    pay.loc[m, "amount_inr"] = round(r["amount_inr"] * 2.5, 2)
    pay.loc[m, ["is_fraud", "fraud_type"]] = [1, "rushed_payment"]

pay = pd.concat([pay, pd.DataFrame(new_rows)], ignore_index=True)
out = HERE / "data"
out.mkdir(exist_ok=True)
pay.to_csv(out / "payments_labelled.csv", index=False, date_format="%Y-%m-%d")
print(f"{len(pay)} paid payments, {int(pay['is_fraud'].sum())} fraud:", pay[pay.is_fraud == 1].fraud_type.value_counts().to_dict())
