# Day 9 — retrieval benchmark: before vs after

**Corpus:** Day 8's heading-based chunks (15 chunks, 3 manuals).
**Metric:** rank of the first chunk from the right manual that contains the answer phrase. The `ranks` column has one entry per query (None = not in top 10).
**Embedder for these numbers:** `lsa-tfidf-fallback` (offline). **Reranker:** not run here, because the model download is blocked in my build environment. Run `uv pip install -e ".[models]"` then `python day09_retrieval/benchmark.py` to get the dense-model and rerank rows.
Full output: `benchmark_output.txt`.

| Query set | Dense (before) hit@1 / MRR | Hybrid RRF hit@1 / MRR | Hybrid + glossary hit@1 / MRR |
|---|---|---|---|
| English, 10 | 7/10 · 0.78 | 6/10 · 0.74 | **9/10 · 0.93** |
| Tamil/English mixed, 10 | 7/10 · 0.75 | 7/10 · 0.75 | **10/10 · 1.00** |
| Held-out mixed, 5 | **4/5 · 0.90** | 4/5 · 0.85 | 3/5 · 0.75 |

## What I learned
- **BM25 catches exact identifiers.** Queries with part numbers (`AV-PMK-300`, `VV-SPO2-8`, `FS-BAT-6`) rank 1st on BM25 every time. That's why hybrid search is worth having even when dense search is good.
- **RRF on its own didn't help here.** With the offline LSA embedder, the "dense" side is already keyword-like, so fusing two similar rankings adds little. With a real multilingual embedding model the two sides disagree more, and that's when RRF pays off.
- **Pure-Tamil queries fail without help** (ranks None for the battery and calibration questions). The manuals are English, so a Tamil query needs either a multilingual embedding model or query expansion.
- **The glossary result is partly overfitted.** I wrote the lay/Tamil → manual-term glossary while looking at these queries. On 5 held-out queries it did *not* help (3/5 vs 4/5). The honest takeaway: a hand glossary is a quick fix for known vocabulary gaps, but it doesn't generalise. The real fix is a multilingual embedding model plus reranking, measured on held-out queries.
- **Bug found by a test:** Python's `\w` regex splits Tamil words at vowel signs, because they are Unicode combining marks. I fixed the tokenizer to include the whole Tamil block (U+0B80–U+0BFF).

## Next
Run with `paraphrase-multilingual-MiniLM-L12-v2` + the `mmarco-mMiniLMv2` cross-encoder and add their rows here. Ask a Tamil-speaking group-mate to check that the Tamil queries read naturally.
