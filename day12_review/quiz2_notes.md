# Quiz 2 revision notes: RAG, embeddings, evals

## Embeddings and retrieval
- An **embedding** is a vector whose position encodes meaning. **Cosine similarity** = (a · b)/(|a||b|). For normalised vectors it's just the dot product.
- A **vector DB** stores vectors + payload (text, source, page) and returns the nearest k.
- **Hit-rate@k**: is the right item anywhere in the top k? **MRR**: the average of 1/rank of the first correct item.
- **BM25**: keyword ranking. Rare words weigh more (IDF), repeated words have diminishing returns, long documents are penalised.
- **Hybrid** = BM25 + dense. **RRF** merges them by rank: Σ 1/(60 + rank).
- **Bi-encoder** (embed separately, fast, whole corpus) vs **cross-encoder** (read query + chunk together, slow, top ~20 only).

## Ingestion
- Chunks too small lose context. Chunks too big blur meaning and waste prompt tokens.
- **Overlap** keeps sentences on chunk boundaries. A **contextual header** (`[manual | section]`) helps chunks match questions.
- **Metadata** (source, page, section) is what makes citations possible.

## Grounded answers and guardrails
- **RAG** = retrieve, then generate only from the retrieved text, with citations.
- **Refusal**: "I don't know" when evidence is weak. That's better than a confident wrong answer.
- **Direct injection** comes from the user. **Indirect injection** hides in retrieved documents, and is harder to stop because the user is innocent.
- **PII masking** happens before the API call (DPDP Act). Only masked text should be traced or logged.

## Evals
- **Golden set**: questions + reference answers + source, written before tuning.
- **Faithfulness**: share of answer claims supported by the retrieved context (catches hallucination).
- **Answer relevance**: does the answer address the question?
- **Context precision**: are relevant chunks ranked high? **Context recall**: was the answer retrieved at all?
- **Held-out data**: never tune on it. That's how you detect overfitting.
- **Tracing**: one trace per request, one span per step, with timings, tokens and scores. It shows *where* a bad answer went wrong.

## 60-second pipeline explanation (self-check)
Question → mask PII → injection screen → evidence check → hybrid retrieve top 4 → drop poisoned chunks → LLM answers only from `<sources>` with [n] citations → citation check → answer with manual, page and section.
