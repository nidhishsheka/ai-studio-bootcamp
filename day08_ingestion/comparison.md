# Day 8 — chunking strategy comparison

**Corpus:** 3 synthetic service manuals (ventilator, infusion pump, patient monitor). 30 parsed elements, including 3 tables.
**Questions:** 10, written the way staff actually ask ("drip pump says blocked but tubing is totally fine"), each with the manual and an answer phrase.
**Metric:** the rank of the first retrieved chunk that is from the right manual *and* contains the answer phrase.
**Embedder used for these numbers:** `lsa-tfidf-fallback` (offline). Rerun `python day08_ingestion/compare.py` with sentence-transformers installed for the real-model numbers.

| Strategy | Chunks | Avg words/chunk | hit@1 | hit@3 | MRR |
|---|---|---|---|---|---|
| fixed-40 (overlap 10) | 32 | 39 | 2/10 | 5/10 | 0.38 |
| fixed-80 (overlap 20) | 16 | 75 | 5/10 | 8/10 | 0.65 |
| heading (max 220) | 15 | 71 | 7/10 | 9/10 | 0.78 |

## What I learned
- **Heading-based chunks won.** Each chunk is one complete topic, and it starts with `[manual | section]`. A question about the "breathing machine battery" matches the *Battery* section of the *ventilator* manual even when the body text doesn't say "ventilator".
- **Chunks that are too small lose context.** At 40 words, a table row or answer gets separated from the words that say what it's about, so the right chunk ranks 3rd–5th or isn't found at all.
- **Tables need special handling.** Writing each row as `Alarm: O2 supply fail; Priority: High; ...` keeps the column names, so a single row still makes sense when retrieved on its own.
- **Keeping page and section in the metadata** is what makes citations possible on Day 10.

## Still weak
"oxygen saturation still blank even with a new finger sensor" fails for every strategy, because it shares almost no words with "SpO2 ... probe". That's a vocabulary gap that keyword-style matching can't bridge. Day 9 tackles it with hybrid search and multilingual dense embeddings.
