# Day 11 — Eval report: RAG v1 on a 30-question golden set

**Golden set:** `data/golden_set.jsonl`, 30 questions. 25 are answerable from the 3 manuals (all 15 sections covered, 3 in Tamil or Tanglish), each with a reference answer, the source manual and section, and an answer phrase. 5 are unanswerable (warranty, price, IPL, MRI, GST), included to test refusal. A script checks that every answer phrase really exists in its section.

**Metrics** (`metrics.py`, RAGAS definitions):

| Metric | What it measures | Needs LLM |
|---|---|---|
| Context precision | Are relevant chunks ranked above irrelevant ones (RAGAS weighted precision@k) | No |
| Context recall | Did any retrieved chunk contain the answer | No |
| Faithfulness | Share of the answer's claims supported by the retrieved sources (Claude as judge) | Yes |
| Answer relevance | Does the answer address the question, judged 1–5 and scaled to 0–1 (Claude as judge) | Yes |
| Refusal | Answerable questions answered, unanswerable ones refused | Partly |

**Tracing:** every question is one trace, with spans for `mask_pii → injection_screen → evidence_check → retrieve → llm_answer → citation_check` (+ judge spans), timings, token usage and scores. Traces go to `results/traces.jsonl`, and to Langfuse when `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` are set. Only the PII-masked question is ever written to a trace, and a test checks this.

## Results (offline run: retrieval + pre-LLM refusal)

Embedder: `lsa-tfidf-fallback`, k = 4. Faithfulness and answer relevance need the API key: run `python day11_evals/run_eval.py` and add them here.

| | Context precision | Context recall | Answerable answered | Unanswerable refused before the LLM |
|---|---|---|---|---|
| Before fix (BM25 gate 3.7) | 0.92 | 0.96 | 24/25 | 1/5 |
| **After fix (BM25 gate 3.0)** | **0.96** | **1.00** | **25/25** | 1/5 |

Faithfulness: `[fill after full run]` · Answer relevance: `[fill after full run]` · Unanswerable refused end-to-end: `[fill after full run]`

## Weakest metric and the fix

**The weakest part was refusal: the pre-LLM evidence gate.** It wrongly refused golden question #16 ("How often should the pump's flow accuracy be tested?"), which scored BM25 3.69 against a 3.7 cut-off. Meanwhile, 3 in-domain questions the manuals *can't* answer (warranty, MRI magnet, GST on pumps) scored 3.8–4.5 and passed. A keyword score measures "is this about our machines", not "is the answer in the manual", so no single threshold separates the two.

**Fix:** the gate now only blocks *clearly* off-topic questions. The threshold went from 3.7 to 3.0, about 0.7 below the lowest of 50 answerable questions. In-domain unanswerables are left to the model's "I don't know" rule and the citation check. Result: answerable questions answered went from 24/25 to 25/25, and context recall from 0.96 to 1.00. The cost is that 2 of the Day 10 off-topic questions now reach the LLM, roughly ₹0.01 each (about 800 input + 100 output tokens on Haiku 5.5), which is cheaper than refusing a nurse's real question.

**Next:** run the full eval to confirm the model refuses the 4 unanswerables that reach it (that's the end-to-end refusal number). Then recalibrate the gate with the real multilingual embedder, which should also fix the one Tamil held-out question the offline embedder can't read.

## Reproduce

```bash
python day11_evals/run_eval.py --offline --tag after_fix     # no key needed
python day11_evals/run_eval.py                               # full: answers + judged metrics
RAG_MIN_BM25=3.7 python day11_evals/run_eval.py --offline --tag before_fix
```
