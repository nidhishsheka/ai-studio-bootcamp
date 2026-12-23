import json
from types import SimpleNamespace

import pytest

from common.embeddings import Embedder
from common.tracing import NullTracer, Tracer
from hybrid import HybridRetriever
from ingest import chunk, load_elements
from ingest.chunkers import Chunk
from metrics import context_precision, context_recall, faithfulness
from rag import RAG

ROW = {"source": "a.pdf", "phrase": "answer here"}
REL, NOISE = Chunk("the answer here", "a.pdf", 1, "S"), Chunk("unrelated", "a.pdf", 1, "S")


def test_context_precision_rewards_ranking_relevant_first():
    assert context_precision([REL, NOISE, NOISE], ROW) == 1.0
    assert context_precision([NOISE, REL], ROW) == 0.5          # relevant at rank 2 -> 1/2
    assert context_precision([NOISE, NOISE], ROW) == 0.0
    assert context_precision([REL, NOISE, REL], ROW) == pytest.approx((1 / 1 + 2 / 3) / 2)


def test_context_recall_and_wrong_source():
    assert context_recall([NOISE, REL], ROW) == 1.0
    other = Chunk("the answer here", "b.pdf", 1, "S")        # right words, wrong manual
    assert context_recall([other], ROW) == 0.0


class FakeJudge:
    def __init__(self, payload):
        self.payload, self.messages = payload, self

    def create(self, **kw):
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.payload)])


def test_faithfulness_is_share_of_supported_claims():
    judge = FakeJudge({"claims": [{"claim": "a", "supported": True}, {"claim": "b", "supported": False},
                                  {"claim": "c", "supported": True}, {"claim": "d", "supported": True}]})
    score, claims = faithfulness(judge, "m", "answer", [REL])
    assert score == 0.75 and len(claims) == 4


def test_tracer_writes_spans_scores_and_never_raw_pii(tmp_path):
    tracer = Tracer(tmp_path / "t.jsonl", use_langfuse=False)
    rag = RAG(HybridRetriever(chunk(load_elements(), "heading"), embedder=Embedder(backend="lsa")), tracer=tracer)
    with tracer.trace("rag-eval", input="[masked upstream]"):
        rag.prepare("Patient Ramesh Kumar on ventilator, O2 supply fail alarm, what to do?")
        tracer.score("context_recall", 1.0)
    rec = json.loads((tmp_path / "t.jsonl").read_text().splitlines()[0])
    assert [s["name"] for s in rec["spans"]] == ["mask_pii", "injection_screen", "evidence_check", "retrieve"]
    assert rec["scores"] == {"context_recall": 1.0}
    assert "Ramesh" not in json.dumps(rec)
    assert all(s["duration_ms"] >= 0 for s in rec["spans"])


def test_null_tracer_is_a_safe_default():
    t = NullTracer()
    with t.trace("x"):
        with t.span("y") as s:
            s.set(output=1)
        t.score("m", 1.0)
