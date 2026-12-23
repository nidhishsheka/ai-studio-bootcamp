"""RAGAS-style metrics for the Day 10 RAG pipeline.

Retrieval metrics (no LLM needed, computed from the golden labels):
  context_precision  - are the relevant chunks ranked at the top? (RAGAS formula, below)
  context_recall     - did any retrieved chunk contain the answer?

Generation metrics (an LLM acts as the judge, same idea as RAGAS):
  faithfulness       - share of the answer's claims that the retrieved sources support
  answer_relevance   - does the answer address the question that was asked? (0-1)

Refusal metric:
  refusal_correct    - answered the answerable questions, refused the unanswerable ones
"""

from ingest.chunkers import Chunk


def is_relevant(chunk: Chunk, row: dict) -> bool:
    """A chunk is relevant if it comes from the right manual and contains the answer phrase."""
    return chunk.source == row["source"] and row["phrase"].lower() in chunk.text.lower()


def context_precision(chunks: list[Chunk], row: dict) -> float:
    """RAGAS context precision@K = sum_k(precision@k * rel_k) / (number of relevant chunks in top K).

    1.0 when every relevant chunk is ranked above every irrelevant one; lower when relevant
    chunks sit below noise; 0.0 when nothing relevant was retrieved.
    """
    rel = [is_relevant(c, row) for c in chunks]
    if not any(rel):
        return 0.0
    total, hits = 0.0, 0
    for k, r in enumerate(rel, start=1):
        if r:
            hits += 1
            total += hits / k  # precision@k, counted only at ranks that are relevant
    return total / sum(rel)


def context_recall(chunks: list[Chunk], row: dict) -> float:
    return 1.0 if any(is_relevant(c, row) for c in chunks) else 0.0


# ---------------------------------------------------------------- LLM-as-judge
FAITHFULNESS_TOOL = {
    "name": "grade_faithfulness",
    "description": "Split the answer into atomic factual claims and mark each as supported or not by the sources.",
    "input_schema": {
        "type": "object",
        "properties": {"claims": {"type": "array", "items": {
            "type": "object",
            "properties": {"claim": {"type": "string"},
                           "supported": {"type": "boolean", "description": "true only if the sources state it"}},
            "required": ["claim", "supported"]}}},
        "required": ["claims"],
    },
}
RELEVANCE_TOOL = {
    "name": "grade_relevance",
    "description": "Score how directly the answer addresses the question.",
    "input_schema": {
        "type": "object",
        "properties": {
            "score": {"type": "integer", "minimum": 1, "maximum": 5,
                      "description": "5 = fully answers exactly what was asked; 3 = partly or with padding; 1 = off-topic"},
            "reason": {"type": "string"}},
        "required": ["score", "reason"],
    },
}
JUDGE_SYSTEM = ("You are a strict evaluator of a hospital equipment-manual assistant. "
                "Judge only from the material given. Citation markers like [1] are not claims.")


def _judge(client, model: str, tool: dict, prompt: str) -> dict:
    resp = client.messages.create(
        model=model, max_tokens=800, temperature=0, system=JUDGE_SYSTEM, tools=[tool],
        tool_choice={"type": "tool", "name": tool["name"]},
        messages=[{"role": "user", "content": prompt}])
    return next(b for b in resp.content if b.type == "tool_use").input


def faithfulness(client, model: str, answer: str, sources: list[Chunk]) -> tuple[float, list[dict]]:
    ctx = "\n\n".join(f"[{i}] {c.text}" for i, c in enumerate(sources, start=1))
    out = _judge(client, model, FAITHFULNESS_TOOL, f"<sources>\n{ctx}\n</sources>\n\n<answer>\n{answer}\n</answer>")
    claims = out.get("claims", [])
    if not claims:
        return 1.0, []
    return sum(c["supported"] for c in claims) / len(claims), claims


def answer_relevance(client, model: str, question: str, answer: str) -> tuple[float, str]:
    out = _judge(client, model, RELEVANCE_TOOL, f"<question>{question}</question>\n\n<answer>\n{answer}\n</answer>")
    return (int(out["score"]) - 1) / 4, out.get("reason", "")
