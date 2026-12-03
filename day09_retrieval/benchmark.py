"""Benchmark retrieval configurations on Day 8's English questions + 10 mixed Tamil/English queries.

Usage: python day09_retrieval/benchmark.py   -> markdown table (paste into benchmark.md)
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "day08_ingestion")]
from hybrid import HybridRetriever, Reranker  # noqa: E402
from ingest import chunk, load_elements  # noqa: E402

HERE = Path(__file__).parent


def rank_of_answer(retriever, q: dict, **kw) -> int | None:
    for rank, hit in enumerate(retriever.search(q["q"], k=10, **kw), start=1):
        if hit.chunk.source == q["source"] and q["answer"].lower() in hit.chunk.text.lower():
            return rank
    return None


def metrics(ranks: list[int | None]) -> str:
    n = len(ranks)
    h1 = sum(r == 1 for r in ranks)
    h3 = sum(r is not None and r <= 3 for r in ranks)
    mrr = sum(1 / r for r in ranks if r) / n
    return f"{h1}/{n} | {h3}/{n} | {mrr:.2f}"


def main() -> None:
    chunks = chunk(load_elements(), "heading")  # Day 8 winner
    reranker = Reranker()
    retriever = HybridRetriever(chunks, reranker=reranker)
    sets = {
        "English (Day 8)": json.loads((ROOT / "day08_ingestion" / "data" / "questions.json").read_text()),
        "Tamil/English mixed": json.loads((HERE / "data" / "mixed_queries.json").read_text()),
        "Held-out mixed (glossary not tuned on these)": json.loads((HERE / "data" / "heldout_queries.json").read_text()),
    }
    configs = {
        "dense only (Day 8 baseline)": dict(mode="dense"),
        "BM25 only": dict(mode="bm25"),
        "hybrid (RRF)": dict(mode="hybrid"),
        "hybrid + glossary": dict(mode="hybrid", expand=True),
    }
    if reranker.available:
        configs["hybrid + glossary + rerank"] = dict(mode="hybrid", expand=True, rerank=True)

    print(f"embedder: {retriever.store.embedder.name} | reranker: "
          f"{Reranker.MODEL if reranker.available else 'unavailable (install sentence-transformers)'}\n")
    for set_name, qs in sets.items():
        print(f"### {set_name} ({len(qs)} queries)\n")
        print("| Config | hit@1 | hit@3 | MRR | ranks |")
        print("|---|---|---|---|---|")
        for name, kw in configs.items():
            ranks = [rank_of_answer(retriever, q, **kw) for q in qs]
            print(f"| {name} | {metrics(ranks)} | {ranks} |")
        print()


if __name__ == "__main__":
    main()
