# Week 2 at AI Studio: building a hospital manual bot that knows when to say "I don't know"

*Draft. Rewrite it in your own words before publishing on dev.to or Hashnode.*

Week 2 of the VB Technologies AI Studio bootcamp was all RAG: getting an LLM to answer from service manuals instead of from memory. Here's the pipeline, day by day, with the one lesson from each day I'd keep.

## Day 7: embeddings, before any LLM
I searched 50 equipment-service FAQs by meaning, with Qdrant as the vector store. The misses taught me the most: "tax rate on the maintenance bill" never found the GST answer with a keyword-like embedder, because the two share no words. That gap is exactly what real embeddings are for.

## Day 8: how you cut the manual decides what you can find
I tried three chunkings of three manuals. Heading-based chunks, each starting with `[manual | section]`, got the right chunk first 7/10 times. 40-word windows managed only 2/10. My first test questions copied the manual's wording and every method scored 10/10, so an evaluation is only as good as its questions.

## Day 9: two retrievers are better than one
BM25 finds part numbers like `AV-PMK-300` instantly. Dense search finds "breathing machine" → ventilator. Reciprocal Rank Fusion merges the two rankings using positions only. Two humbling moments:
- My Tamil queries failed because Python's `\w` splits Tamil words at vowel signs.
- My hand-written glossary scored 10/10, but it didn't help on 5 held-out queries. It was overfitted.

## Day 10: guardrails in layers
PII masking → injection screen → evidence check → retrieval → drop poisoned chunks → cited answer → citation check. No single layer is enough. A regex catches "ignore previous instructions" but not a paraphrase in Tamil.

## Day 11: the eval found a bug my tests didn't
A 30-question golden set showed a real question ("how often should flow accuracy be tested?") being refused, at BM25 3.69 against a 3.7 gate. A keyword score can't separate "about our machines" from "answered in our manuals". I lowered the gate to block only clearly off-topic questions and let the model's "I don't know" handle the rest. Answerable questions answered went from 24/25 to 25/25.

<!-- Add your real faithfulness / answer relevance numbers from `python day11_evals/run_eval.py` here. -->

## What I'd tell myself on Day 7
Write the evaluation first. Every real improvement this week came from a number moving on a test set I hadn't tuned on.
