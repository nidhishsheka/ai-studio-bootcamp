"""Process all 15 invoices: extract -> validate -> auto-approve or send to the human approval queue.

Usage:
    python day15_invoices/run.py                 # rules: text layer + Tesseract OCR (free, offline)
    python day15_invoices/run.py --method vision # Claude reads the PDF (needs ANTHROPIC_API_KEY)
Writes results/accuracy_<method>.csv, results/approval_queue_<method>.json, results/summary_<method>.json
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from dotenv import load_dotenv  # noqa: E402

from invoices.extract import extract_rules, extract_vision  # noqa: E402
from invoices.validate import validate  # noqa: E402

load_dotenv()
FIELDS = ["invoice_no", "invoice_date", "seller_name", "seller_gstin", "buyer_gstin",
          "taxable_value", "cgst", "sgst", "igst", "grand_total", "line_items"]
AUTO_APPROVE_CONFIDENCE = 0.9


def field_ok(field: str, got, want) -> bool:
    if field == "line_items":
        return len(got) == len(want) and all(abs(g.amount - w["amount"]) < 0.01 and g.qty == w["qty"]
                                              for g, w in zip(got, want))
    if isinstance(want, float):
        return got is not None and abs(got - want) < 0.01
    return got == want


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", choices=["rules", "vision"], default="rules")
    args = ap.parse_args()
    client = model = None
    if args.method == "vision":
        if not os.getenv("ANTHROPIC_API_KEY"):
            sys.exit("ANTHROPIC_API_KEY missing in .env")
        import anthropic
        client, model = anthropic.Anthropic(), os.getenv("LLM_MODEL", "claude-haiku-5-5")

    truth = json.loads((HERE / "data" / "ground_truth.json").read_text())
    rows, queue = [], []
    for name, gt in truth.items():
        path = HERE / "data" / "invoices" / name
        ex = extract_rules(path) if args.method == "rules" else extract_vision(path, client, model)
        issues = validate(ex.invoice)
        auto = ex.confidence >= AUTO_APPROVE_CONFIDENCE and not issues
        oks = {f: field_ok(f, getattr(ex.invoice, f), gt["printed"][f]) for f in FIELDS}
        rows.append({"invoice": name, "kind": gt["kind"], "method": ex.method, "confidence": ex.confidence,
                     "decision": "auto_approved" if auto else "approval_queue", "issues": "; ".join(issues),
                     "planted_issue": gt["planted_issue"] or "", **{f: int(v) for f, v in oks.items()}})
        if not auto:
            queue.append({"invoice": name, "confidence": ex.confidence, "issues": issues or ["low extraction confidence"],
                          "extracted": ex.invoice.model_dump()})
        print(f"{name} {ex.method:<6} conf={ex.confidence:.2f} {'AUTO ' if auto else 'QUEUE'} {issues[:1]}")

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    with open(out / f"accuracy_{args.method}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    (out / f"approval_queue_{args.method}.json").write_text(json.dumps(queue, indent=2, default=str))

    n_fields = len(rows) * len(FIELDS)
    planted = [r for r in rows if r["planted_issue"]]
    summary = {
        "method": args.method,
        "field_accuracy": round(sum(r[f] for r in rows for f in FIELDS) / n_fields, 3),
        "per_field": {f: f"{sum(r[f] for r in rows)}/{len(rows)}" for f in FIELDS},
        "auto_approved": sum(r["decision"] == "auto_approved" for r in rows),
        "sent_to_queue": len(queue),
        "planted_errors_caught": f"{sum(r['decision'] == 'approval_queue' for r in planted)}/{len(planted)}",
        "wrongly_auto_approved": [r["invoice"] for r in rows
                                  if r["decision"] == "auto_approved" and not all(r[f] for f in FIELDS)],
    }
    (out / f"summary_{args.method}.json").write_text(json.dumps(summary, indent=2))
    print("\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
