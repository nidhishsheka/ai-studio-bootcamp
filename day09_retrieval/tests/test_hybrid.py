import pytest

from common.embeddings import Embedder
from hybrid import HybridRetriever, Reranker, expand_query, rrf, tokenize
from ingest import chunk, load_elements

CHUNKS = chunk(load_elements(), "heading")


@pytest.fixture(scope="module")
def retriever():
    return HybridRetriever(CHUNKS, embedder=Embedder(backend="lsa"))


def test_rrf_rewards_agreement():
    # doc 2 is 2nd in both lists, so it beats docs that are 1st in only one list
    assert rrf([[1, 2, 3], [4, 2, 5]])[0] == 2


def test_tokenize_keeps_tamil_and_part_numbers():
    assert tokenize("பேட்டரி FS-BAT-6") == ["பேட்டரி", "fs", "bat", "6"]


def test_expand_query_appends_not_replaces():
    q = expand_query("drip pump block")
    assert q.startswith("drip pump block") and "infusion pump" in q and "occlusion" in q


def test_bm25_finds_part_numbers(retriever):
    top = retriever.search("AV-BAT-31", k=1, mode="bm25")[0].chunk
    assert top.section == "5. Battery" and top.source.startswith("aerovent")


def test_source_filter(retriever):
    hits = retriever.search("battery", k=5, mode="hybrid", source="flowsure_p20_infusion_pump.pdf")
    assert hits and all(h.chunk.source == "flowsure_p20_infusion_pump.pdf" for h in hits)


def test_rerank_without_model_fails_clearly(retriever):
    retriever.reranker = Reranker.__new__(Reranker)
    retriever.reranker.model = None
    with pytest.raises(RuntimeError, match="reranker unavailable"):
        retriever.search("x", rerank=True)
