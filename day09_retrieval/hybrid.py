"""Day 9: hybrid retrieval = BM25 (keywords) + dense (embeddings), fused with RRF, then optional reranking.

    retriever = HybridRetriever(chunks)
    retriever.search("pump door latch odanji pochu", k=5, mode="hybrid", expand=True, rerank=True)
"""

import os
import re
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from common.embeddings import Embedder
from ingest.chunkers import Chunk
from ingest.store import ChunkStore

# Lay / Tamil / Tanglish terms -> manual vocabulary. Appended to the query, never replacing it.
GLOSSARY = {
    "breathing machine": "ventilator", "வென்டிலேட்டர்": "ventilator", "சுவாச": "ventilator",
    "drip": "infusion pump", "டிரிப்": "infusion pump", "பம்ப்": "pump",
    "oxygen saturation": "SpO2", "saturation": "SpO2", "finger sensor": "SpO2 probe", "ஆக்சிஜன்": "oxygen O2 SpO2",
    "bp": "NIBP blood pressure", "பிபி": "NIBP blood pressure", "இரத்த அழுத்தம்": "NIBP blood pressure",
    "monitor": "patient monitor", "மானிட்டர்": "patient monitor",
    "battery": "battery runtime", "பேட்டரி": "battery runtime",
    "screen": "display screen", "ஸ்கிரீன்": "display screen",
    "door": "door latch", "கதவு": "door latch",
    "alarm": "alarm", "அலாரம்": "alarm",
    "blocked": "occlusion", "block": "occlusion", "அடைப்பு": "occlusion",
    "calibrate": "calibration", "கேலிப்ரேஷன்": "calibration",
    "wall oxygen": "O2 supply", "cylinder": "O2 supply cylinder",
    "flicker": "flicker backlight inverter", "மின்னுது": "flicker backlight inverter",
    "odanji": "broken", "udanju": "broken", "உடைந்து": "broken",
    "maathanum": "replace", "மாற்ற": "replace",
}

# \w alone splits Tamil words at vowel signs (they are combining marks), so include the whole Tamil block.
TOKEN = re.compile(r"[\w\u0B80-\u0BFF]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


def expand_query(q: str) -> str:
    low = q.lower()
    extra = [v for k, v in GLOSSARY.items() if k.lower() in low]
    return f"{q} {' '.join(extra)}" if extra else q


def rrf(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal Rank Fusion: score(d) = sum over rankings of 1 / (k + rank(d))."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0.0) + 1.0 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


class Reranker:
    """Cross-encoder reranker (multilingual). Needs sentence-transformers; otherwise unavailable."""

    MODEL = os.getenv("RERANK_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")

    def __init__(self):
        try:
            from sentence_transformers import CrossEncoder
            self.model = CrossEncoder(self.MODEL)
        except Exception:  # not installed or model download blocked
            self.model = None

    @property
    def available(self) -> bool:
        return self.model is not None

    def rerank(self, query: str, chunks: list[Chunk]) -> list[int]:
        scores = self.model.predict([(query, c.text) for c in chunks])
        return sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)


@dataclass
class Hit:
    chunk: Chunk
    idx: int


class HybridRetriever:
    def __init__(self, chunks: list[Chunk], embedder: Embedder | None = None, reranker: Reranker | None = None):
        self.chunks = chunks
        self.store = ChunkStore(embedder or Embedder())
        self.store.add(chunks)
        self.bm25 = BM25Okapi([tokenize(c.text) for c in chunks])
        self.reranker = reranker

    def _dense(self, q: str, n: int, source: str | None) -> list[int]:
        return [self.chunks.index(c) for c, _ in self.store.search(q, n, source)]

    def _sparse(self, q: str, n: int, source: str | None) -> list[int]:
        scores = self.bm25.get_scores(tokenize(q))
        order = sorted(range(len(self.chunks)), key=lambda i: scores[i], reverse=True)
        order = [i for i in order if scores[i] > 0 and (source is None or self.chunks[i].source == source)]
        return order[:n]

    def search(self, query: str, k: int = 5, mode: str = "hybrid", expand: bool = False,
               rerank: bool = False, source: str | None = None, candidates: int = 20) -> list[Hit]:
        q = expand_query(query) if expand else query
        if mode == "dense":
            order = self._dense(q, candidates, source)
        elif mode == "bm25":
            order = self._sparse(q, candidates, source)
        elif mode == "hybrid":
            order = rrf([self._dense(q, candidates, source), self._sparse(q, candidates, source)])[:candidates]
        else:
            raise ValueError(mode)
        if rerank:
            if not (self.reranker and self.reranker.available):
                raise RuntimeError("reranker unavailable: install sentence-transformers with internet access")
            cands = [self.chunks[i] for i in order]
            order = [order[j] for j in self.reranker.rerank(q, cands)]
        return [Hit(self.chunks[i], i) for i in order[:k]]
