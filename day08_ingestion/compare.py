"""Compare the two chunking strategies on the same 10 questions.

Usage: python day08_ingestion/compare.py   -> prints a markdown table (paste into comparison.md)
A question is a hit if a retrieved chunk comes from the right manual AND contains the answer phrase.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common.embeddings import Embedder  # noqa: E402
from ingest import chunk, load_elements  # noqa: E402
from ingest.store import ChunkStore  # noqa: E402

HERE = Path(__file__).parent
K = 3


def rank_of_answer(store: ChunkStore, q: dict, k: int = 10) -> int | None:
    """1-based rank of the first chunk that holds the answer, or None if not in the top k."""
    for rank, (c, _) in enumerate(store.search(q["q"], k), start=1):
        if c.source == q["source"] and q["answer"].lower() in c.text.lower():
            return rank
    return None


def evaluate(store: ChunkStore, questions: list[dict]) -> dict:
    ranks = [rank_of_answer(store, q) for q in questions]
    n = len(ranks)
    return {
        "ranks": ranks,
        "hit@1": sum(r == 1 for r in ranks),
        "hit@3": sum(r is not None and r <= K for r in ranks),
        "mrr": sum(1 / r for r in ranks if r) / n,  # mean reciprocal rank
    }


def main() -> None:
    questions = json.loads((HERE / "data" / "questions.json").read_text())
    elements = load_elements()
    print(f"parsed {len(elements)} elements from {len({e.source for e in elements})} PDFs\n")
    rows = []
    configs = {  # label -> (strategy, kwargs)
        "fixed-40 (overlap 10)": ("fixed", {"size": 40, "overlap": 10}),
        "fixed-80 (overlap 20)": ("fixed", {"size": 80, "overlap": 20}),
        "heading (max 220)": ("heading", {}),
    }
    for name, (strategy, kw) in configs.items():
        chunks = chunk(elements, strategy, **kw)
        emb = Embedder()
        store = ChunkStore(emb)
        store.add(chunks)
        res = evaluate(store, questions)
        avg = sum(c.n_words for c in chunks) / len(chunks)
        rows.append((name, len(chunks), avg, res))
        print(f"{name:<22} rank of answer per question: {res['ranks']}")
    print(f"\nembedder: {emb.name}\n")
    nq = len(questions)
    print("| Strategy | Chunks | Avg words/chunk | hit@1 | hit@3 | MRR |")
    print("|---|---|---|---|---|---|")
    for name, n, avg, r in rows:
        print(f"| {name} | {n} | {avg:.0f} | {r['hit@1']}/{nq} | {r['hit@3']}/{nq} | {r['mrr']:.2f} |")


if __name__ == "__main__":
    main()
