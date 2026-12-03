"""Generate a synthetic vendor-payments dataset (no real data).

Writes data/vendors.csv and data/payments.csv. Deterministic (seed 42).
Seeded patterns so the queries have something to find:
  - a few duplicate invoices (same vendor + invoice_no paid twice)
  - late payments (paid after due date)
  - some unpaid invoices (paid_on empty)
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)
OUT = Path(__file__).parent / "data"
OUT.mkdir(exist_ok=True)

CITIES = ["Coimbatore", "Chennai", "Bengaluru", "Madurai", "Mangaluru", "Kochi"]
NAMES = [  # (name, category)
    ("Apex Medical Spares", "Spare Parts"), ("BioCal Labs", "Calibration"), ("Swift Logistics", "Logistics"),
    ("MediSupply Co", "Consumables"), ("NetCore IT", "IT Services"), ("CleanTech Facility", "Facility"),
    ("Precision Calibrators", "Calibration"), ("Kaveri Traders", "Consumables"), ("Lotus Biomed", "Spare Parts"),
    ("Orion Parts", "Spare Parts"), ("Vega Consumables", "Consumables"), ("Nila Transport", "Logistics"),
    ("Sri Ganesh Electricals", "Facility"), ("Zenith IT Solutions", "IT Services"), ("Delta Instruments", "Calibration"),
    ("Kovai Medical Agencies", "Consumables"), ("Pioneer Gas Supply", "Consumables"), ("Coastal Couriers", "Logistics"),
    ("Arun Enterprises", "Facility"), ("Trident Biomedical", "Spare Parts"),
]
CUTOFF = date(2026, 11, 30)  # data snapshot date: nothing is paid after this

vendors = []
for i, (name, category) in enumerate(NAMES, start=1):
    vendors.append({
        "vendor_id": f"V{i:03d}",
        "name": name,
        "category": category,
        "city": random.choice(CITIES),
        "payment_terms_days": random.choice([15, 30, 45]),
    })

payments = []
pid = 1
start = date(2026, 1, 1)
for _ in range(600):
    v = random.choices(vendors, weights=[(20 - i) ** 1.3 + 3 for i in range(20)])[0]
    inv_date = start + timedelta(days=random.randint(0, 300))
    due = inv_date + timedelta(days=v["payment_terms_days"])
    r = random.random()
    if r < 0.05:
        paid = None  # unpaid
    elif r < 0.25:
        paid = due + timedelta(days=random.randint(1, 40))  # late
    else:
        paid = inv_date + timedelta(days=random.randint(1, v["payment_terms_days"]))
    if paid and paid > CUTOFF:
        paid = None  # not paid yet as of the snapshot
    amount = round(random.lognormvariate(10.5, 0.8), 2)  # roughly 10k-150k INR
    payments.append({
        "payment_id": pid, "vendor_id": v["vendor_id"],
        "invoice_no": f"INV-{v['vendor_id']}-{random.randint(1000, 9999)}",
        "invoice_date": inv_date, "due_date": due,
        "paid_on": paid or "", "amount_inr": amount,
        "status": "unpaid" if paid is None else "paid",
    })
    pid += 1

# Seed 8 duplicate payments: same vendor + invoice_no + amount, paid again a few days later.
for orig in random.sample([p for p in payments if p["status"] == "paid"], 8):
    dup = dict(orig, payment_id=pid, paid_on=min(orig["paid_on"] + timedelta(days=random.randint(2, 20)), CUTOFF))
    payments.append(dup)
    pid += 1

for fname, rows in [("vendors.csv", vendors), ("payments.csv", payments)]:
    with open(OUT / fname, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
print(f"wrote {len(vendors)} vendors and {len(payments)} payments to {OUT}")
