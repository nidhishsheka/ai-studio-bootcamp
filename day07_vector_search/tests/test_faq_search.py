import numpy as np
from qdrant_client import QdrantClient

from common.embeddings import Embedder
from faq_search import build_index, hit_rate, load_faqs, search


def setup():
    emb, client = Embedder(backend="lsa"), QdrantClient(":memory:")
    build_index(load_faqs(), emb, client)
    return emb, client


def test_vectors_are_normalised():
    emb = Embedder(backend="lsa").fit(["ventilator alarm", "infusion pump occlusion", "gst on invoice"])
    v = emb.encode(["pump alarm"])
    assert np.isclose(np.linalg.norm(v[0]), 1.0, atol=1e-5)


def test_exact_question_ranks_first():
    emb, client = setup()
    assert search("How do I renew my AMC?", emb, client, k=1)[0][0] == 8


def test_hit_rate_counts():
    emb, client = setup()
    rate, rows = hit_rate([{"query": "How do I renew my AMC?", "expected": 8},
                           {"query": "How do I renew my AMC?", "expected": 50}], emb, client, k=1)
    assert rate == 0.5 and rows[0]["hit"] and not rows[1]["hit"]
