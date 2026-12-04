"""Day 11: evaluate the Day 10 RAG pipeline on the 30-question golden set, with tracing.

Usage:
    python day11_evals/run_eval.py --offline          # retrieval + refusal metrics, no API key needed
    python day11_evals/run_eval.py                    # full run: answers + LLM-judged metrics (needs ANTHROPIC_API_KEY)
    python day11_evals/run_eval.py --k 3              # try a different number of retrieved chunks

Writes results/eval_<tag>.csv (one row per question), results/summary_<tag>.json and
appends one trace per question to results/traces.jsonl (and to Langfuse if keys are set).
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "day08_ingestion"), str(ROOT / "day09_retrieval"), str(ROOT / "day10_rag")]

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

import rag as rag_module  # noqa: E402
from common.tracing import Tracer  # noqa: E402
from metrics import answer_relevance, context_precision, context_recall, faithfulness  # noqa: E402
from rag import RAG, RagResult  # noqa: E402

HERE = Path(__file__).parent
RESULTS = HERE / "results"


def load_golden() -> list[dict]:
    return [json.loads(line) for line in (HERE / "data" / "golden_set.jsonl").read_text().splitlines() if line.strip()]


def evaluate(rag: RAG, rows: list[dict], tracer, use_llm: bool, judge_model: str) -> list[dict]:
    out = []
    for row in rows:
        with tracer.trace("rag-eval", input=row["question"], golden_id=row["id"]) as tr:
            if use_llm:
                res = rag.answer(row["question"])
                status, answer, sources = res.status, res.answer, res.sources
            else:
                prep = rag.prepare(row["question"])
                if isinstance(prep, RagResult):
                    status, answer, sources = prep.status, prep.answer, []
                else:
                    status, answer, sources = "would_call_llm", "", prep[1]
            refused = status.startswith("refused") or status.startswith("blocked") or status == "failed_citation_check"
            r = {"id": row["id"], "question": row["question"], "answerable": row["answerable"], "status": status,
                 "refusal_correct": float(refused != row["answerable"]),
                 "retrieved": " | ".join(f"{c.source.split('_')[0]}:{c.section}" for c in sources)}
            if row["answerable"]:
                r["context_precision"] = round(context_precision(sources, row), 3)
                r["context_recall"] = context_recall(sources, row)
            if use_llm and status == "answered":
                with tracer.span("judge_faithfulness", as_type="evaluator") as s:
                    r["faithfulness"], claims = faithfulness(rag.client, judge_model, answer, sources)
                    s.set(output=r["faithfulness"], claims=claims)
                with tracer.span("judge_relevance", as_type="evaluator") as s:
                    r["answer_relevance"], reason = answer_relevance(rag.client, judge_model, row["question"], answer)
                    s.set(output=r["answer_relevance"], reason=reason)
                r["answer"] = answer
            if tr is not None:
                tr["output"] = {"status": status, "answer": answer}
            for m in ("context_precision", "context_recall", "faithfulness", "answer_relevance", "refusal_correct"):
                tracer.score(m, r.get(m))
        out.append(r)
        print(f"#{row['id']:>2} {status:<22} " + " ".join(
            f"{m[:4]}={r[m]:.2f}" for m in ("context_precision", "faithfulness", "answer_relevance") if m in r))
    return out


def summarise(results: list[dict]) -> dict:
    def avg(m, rows):
        vals = [r[m] for r in rows if m in r]
        return round(mean(vals), 3) if vals else None
    ans = [r for r in results if r["answerable"]]
    unans = [r for r in results if not r["answerable"]]
    return {
        "n": len(results),
        "context_precision": avg("context_precision", ans),
        "context_recall": avg("context_recall", ans),
        "faithfulness": avg("faithfulness", results),
        "answer_relevance": avg("answer_relevance", results),
        "answerable_answered": f"{sum(r['refusal_correct'] for r in ans):.0f}/{len(ans)}",
        "unanswerable_refused": f"{sum(r['refusal_correct'] for r in unans):.0f}/{len(unans)}",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="no LLM: retrieval and pre-LLM refusal metrics only")
    ap.add_argument("--k", type=int, default=rag_module.K, help="chunks retrieved per question")
    ap.add_argument("--tag", default=None, help="name for the output files (default: offline/full + k)")
    ap.add_argument("--judge-model", default=os.getenv("JUDGE_MODEL", os.getenv("LLM_MODEL", "claude-haiku-5-5")))
    args = ap.parse_args()

    client = None
    if not args.offline:
        if not os.getenv("ANTHROPIC_API_KEY"):
            sys.exit("ANTHROPIC_API_KEY missing in .env (or run with --offline)")
        import anthropic
        client = anthropic.Anthropic()

    rag_module.K = args.k
    tag = args.tag or f"{'offline' if args.offline else 'full'}_k{args.k}"
    tracer = Tracer(RESULTS / "traces.jsonl")
    rag = RAG(client=client, tracer=tracer)
    print(f"embedder: {rag.retriever.store.embedder.name} | k={args.k} | "
          f"langfuse: {'on' if tracer.langfuse_enabled else 'off (local traces only)'}\n")

    results = evaluate(rag, load_golden(), tracer, use_llm=not args.offline, judge_model=args.judge_model)
    tracer.flush()

    RESULTS.mkdir(exist_ok=True)
    fields = sorted({k for r in results for k in r}, key=lambda k: list(results[0]).index(k) if k in results[0] else 99)
    with open(RESULTS / f"eval_{tag}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(results)
    summary = {"tag": tag, "embedder": rag.retriever.store.embedder.name, "k": args.k, **summarise(results)}
    (RESULTS / f"summary_{tag}.json").write_text(json.dumps(summary, indent=2))
    print("\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
