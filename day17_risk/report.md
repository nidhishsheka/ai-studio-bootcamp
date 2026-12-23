# Day 17 — Fraud risk scoring

**Data:** 583 paid payments from Day 3, plus bank accounts and fraud labels (`generate_fraud_data.py`, synthetic). There are 22 frauds of 4 types: 8 duplicates, 5 payments to a new bank account, 5 split invoices just under the ₹1,00,000 approval limit, and 4 rushed payments (paid the same day as the invoice, 2.5× normal size). **No rule targets the rushed payments.** They're there to test whether the ML finds what the rules don't.

**Method (`risk.py`):** risk = 0.6 × rule score + 0.4 × Isolation Forest score.
- **Rules** (each with a reason a finance person can check): duplicate 1.0, new bank account 0.9, round amount just under the approval limit 0.6, more than 3× the vendor median 0.5.
- **Isolation Forest** looks at log(amount / vendor median), pay speed (days to pay ÷ payment terms) and the round-near-limit flag. It needs no labels: it scores how easy a payment is to isolate from the rest.

| Method | precision@10 | recall@22 |
|---|---|---|
| Rules only | 1.0 | 0.86 |
| Isolation Forest only | 0.5 | 0.23 |
| **Combined** | **1.0** | **0.86** |

The top 10 with reasons are in `results/top10.md`. All 10 are real frauds: 3 duplicates, 5 split invoices and 2 bank-account changes.

## Honest reading
- **The rules' perfect score is partly circular:** I wrote them for patterns I planted. Real fraud includes patterns nobody wrote a rule for.
- **The ML adds only a little here.** For the rushed payments, which have no rule, Isolation Forest alone ranks them 23rd, 36th, 69th and 151st of 583. The combined score lifts one of them to 19th, inside the top 22. With only 3 features, "unusual" mostly means "big".
- **Why false positives are costly:** every flag is a payment a finance person must hold and investigate, and a held payment to a genuine vendor damages the relationship and may break payment terms. So precision on the top of the list matters more than catching everything. That's why the output is a short ranked list with reasons, not a yes/no.

## Next
Add features that capture the rushed pattern (pay speed per vendor, who approved, time of day). Then measure precision on fraud types the rules were *not* written for, kept as a held-out set.
