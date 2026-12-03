"""Run the triager on the 20 labelled samples and write an accuracy sheet.

Usage:
    python day05_triager/evaluate.py --prompt v1
    python day05_triager/evaluate.py --prompt v2
Writes results/accuracy_<version>.csv and prints per-field and overall accuracy.
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from triager import triage

HERE = Path(__file__).parent
FIELDS = ["equipment", "urgency", "hospital", "next_action"]


def norm(v):
    return v.strip().lower() if isinstance(v, str) else v


def score(pred: dict, gold: dict) -> dict[str, bool]:
    return {f: norm(pred.get(f)) == norm(gold.get(f)) for f in FIELDS}


def summarise(rows: list[dict]) -> dict:
    n = len(rows)
    per_field = {f: sum(r[f"{f}_ok"] for r in rows) / n for f in FIELDS}
    all_ok = sum(all(r[f"{f}_ok"] for f in FIELDS) for r in rows)
    return {"per_field": per_field, "all_fields_correct": all_ok, "n": n}


def main() -> None:
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", default="v2", choices=["v1", "v2"])
    ap.add_argument("--model", default=os.getenv("LLM_MODEL", "claude-haiku-5-5"))
    args = ap.parse_args()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY missing in .env")

    client = anthropic.Anthropic()
    samples = [json.loads(l) for l in open(HERE / "data" / "samples.jsonl")]
    rows = []
    for s in samples:
        try:
            pred = triage(client, s["text"], args.model, args.prompt).model_dump(mode="json")
        except Exception as e:  # keep going; a failed sample scores 0 on every field
            pred = {"error": str(e)[:100]}
        ok = score(pred, s["gold"])
        rows.append({"id": s["id"], **{f"{f}_pred": pred.get(f) for f in FIELDS},
                     **{f"{f}_gold": s["gold"][f] for f in FIELDS}, **{f"{f}_ok": ok[f] for f in FIELDS}})
        print(f"#{s['id']:>2} {'OK ' if all(ok.values()) else 'ERR'} {pred}")

    out = HERE / "results" / f"accuracy_{args.prompt}.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    s = summarise(rows)
    print(f"\nprompt {args.prompt} on {args.model}: {s['all_fields_correct']}/{s['n']} fully correct")
    for f, acc in s["per_field"].items():
        print(f"  {f:<12} {acc:.0%}")
    print(f"sheet: {out}")


if __name__ == "__main__":
    main()
