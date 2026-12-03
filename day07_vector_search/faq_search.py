"""Day 7: search 50 FAQs by meaning with embeddings + Qdrant. No LLM.

Usage:
    python day07_vector_search/faq_search.py "drip pump says line blocked"   # top-3 answers
    python day07_vector_search/faq_search.py --eval                          # hit-rate on 10 test queries
"""

import argparse
import json
import sys
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common.embeddings import Embedder  # noqa: E402

HERE = Path(__file__).parent
COLLECTION = "faqs"


def load_faqs() -> list[dict]:
    return json.loads((HERE / "data" / "faqs.json").read_text())


def build_index(faqs: list[dict], embedder: Embedder, client: QdrantClient) -> None:
    # Embed question + answer together so queries can match either.
    texts = [f"{f['q']} {f['a']}" for f in faqs]
    embedder.fit(texts)
    vecs = embedder.encode(texts)
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(COLLECTION, vectors_config=VectorParams(size=vecs.shape[1], distance=Distance.COSINE))
    client.upsert(COLLECTION, [PointStruct(id=f["id"], vector=v.tolist(), payload=f) for f, v in zip(faqs, vecs)])


def search(query: str, embedder: Embedder, client: QdrantClient, k: int = 3) -> list[tuple[int, float, dict]]:
    qv = embedder.encode([query])[0].tolist()
    hits = client.query_points(COLLECTION, query=qv, limit=k).points
    return [(h.id, h.score, h.payload) for h in hits]


def hit_rate(queries: list[dict], embedder: Embedder, client: QdrantClient, k: int = 3) -> tuple[float, list[dict]]:
    rows = []
    for q in queries:
        ids = [h[0] for h in search(q["query"], embedder, client, k)]
        rows.append({"query": q["query"], "expected": q["expected"], "top_k": ids, "hit": q["expected"] in ids})
    return sum(r["hit"] for r in rows) / len(rows), rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="?")
    ap.add_argument("--eval", action="store_true")
    ap.add_argument("-k", type=int, default=3)
    args = ap.parse_args()

    embedder, client = Embedder(), QdrantClient(":memory:")
    build_index(load_faqs(), embedder, client)
    print(f"embedder: {embedder.name}")

    if args.eval:
        queries = json.loads((HERE / "data" / "test_queries.json").read_text())
        rate, rows = hit_rate(queries, embedder, client, args.k)
        for r in rows:
            print(f"{'HIT ' if r['hit'] else 'MISS'} expected {r['expected']:>2} got {r['top_k']}  {r['query']}")
        print(f"\nhit-rate@{args.k} = {sum(r['hit'] for r in rows)}/{len(rows)} ({rate:.0%})")
    elif args.query:
        for fid, score, p in search(args.query, embedder, client, args.k):
            print(f"[{fid}] {score:.3f}  Q: {p['q']}\n      A: {p['a']}")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
