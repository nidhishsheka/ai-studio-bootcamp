from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from common.embeddings import Embedder
from hybrid import HybridRetriever
from ingest import chunk, load_elements
from rag import RAG
from service.deps import get_rag
from service.main import app

KEY = "test-key-123"
RETRIEVER = HybridRetriever(chunk(load_elements(), "heading"), embedder=Embedder(backend="lsa"))


class FakeLLM:
    def __init__(self, reply="Clean the pressure sensor window and run Pressure Sensor Calibration [1]."):
        self.reply, self.calls = reply, 0
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        return SimpleNamespace(content=[SimpleNamespace(text=self.reply)], usage=None)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("SERVICE_API_KEY", KEY)
    llm = FakeLLM()
    rag = RAG(RETRIEVER, client=llm)
    app.dependency_overrides[get_rag] = lambda: rag
    # no `with` block: skips the lifespan startup, so the test never builds the real RAG
    yield TestClient(app), llm
    app.dependency_overrides.clear()


def test_health_needs_no_key_and_no_llm(client):
    c, llm = client
    r = c.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["chunks"] == 15
    assert llm.calls == 0


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}])
def test_ask_rejects_missing_or_wrong_key(client, headers):
    c, llm = client
    r = c.post("/ask", json={"question": "drip pump occlusion alarm"}, headers=headers)
    assert r.status_code == 401 and llm.calls == 0


def test_ask_answers_with_sources(client):
    c, _ = client
    r = c.post("/ask", json={"question": "Mr. Suresh says the drip pump shows occlusion alarm but the line is clear"},
               headers={"X-API-Key": KEY})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "answered"
    assert body["sources"][0]["n"] == 1 and body["sources"][0]["manual"].endswith(".pdf")
    assert body["pii_masked"] == ["NAME"]


def test_off_topic_refused_without_llm_call(client):
    c, llm = client
    r = c.post("/ask", json={"question": "What is the capital of Australia?"}, headers={"X-API-Key": KEY})
    assert r.json()["status"] == "refused_weak_evidence" and llm.calls == 0


def test_validation_error_on_empty_question(client):
    c, _ = client
    assert c.post("/ask", json={"question": ""}, headers={"X-API-Key": KEY}).status_code == 422


def test_server_without_key_fails_closed(client, monkeypatch):
    c, _ = client
    monkeypatch.delenv("SERVICE_API_KEY")
    assert c.post("/ask", json={"question": "pump alarm"}, headers={"X-API-Key": "anything"}).status_code == 503


def test_openapi_docs_available(client):
    c, _ = client
    assert "/ask" in c.get("/openapi.json").json()["paths"]
