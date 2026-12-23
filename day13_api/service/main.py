"""Day 13: the Day 10 RAG pipeline as a web API.

Run:   uvicorn service.main:app --app-dir day13_api --reload
Docs:  http://127.0.0.1:8000/docs
Call:  curl -X POST localhost:8000/ask -H "X-API-Key: $SERVICE_API_KEY" \
            -H "Content-Type: application/json" -d '{"question": "drip pump says blocked"}'
"""

import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "day08_ingestion"), str(ROOT / "day09_retrieval"), str(ROOT / "day10_rag")]

from dotenv import load_dotenv  # noqa: E402
from fastapi import Depends, FastAPI, Request  # noqa: E402

from service.deps import get_rag, require_api_key  # noqa: E402
from service.schemas import AskRequest, AskResponse, HealthResponse, Source  # noqa: E402
from service.streaming import router as streaming_router  # noqa: E402

load_dotenv()
log = logging.getLogger("service")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Build the retriever once at startup (embedding the manuals is the slow part), not per request.
    from rag import RAG
    client = None
    if os.getenv("ANTHROPIC_API_KEY"):
        import anthropic
        client = anthropic.Anthropic()
    app.state.rag = RAG(client=client)
    log.info("RAG ready: %d chunks, llm=%s", len(app.state.rag.retriever.chunks), bool(client))
    yield


app = FastAPI(title="AMC Manual Assistant", version="1.0.0", lifespan=lifespan,
              description="Answers biomedical equipment questions from service manuals, with citations.")


app.include_router(streaming_router)  # Day 20: /ask/stream and /feedback


@app.middleware("http")
async def log_requests(request: Request, call_next):
    # Log method, path, status and latency only. Never the body: questions can contain patient details.
    start = time.perf_counter()
    response = await call_next(request)
    log.info("%s %s -> %d (%.0f ms)", request.method, request.url.path, response.status_code,
             (time.perf_counter() - start) * 1000)
    return response


@app.get("/health", response_model=HealthResponse)
def health(rag=Depends(get_rag)) -> HealthResponse:
    """Liveness check. Deliberately does NOT call the LLM: health must stay up even if the LLM is down."""
    return HealthResponse(status="ok", chunks=len(rag.retriever.chunks), llm_configured=rag.client is not None)


@app.post("/ask", response_model=AskResponse, dependencies=[Depends(require_api_key)])
def ask(body: AskRequest, rag=Depends(get_rag)) -> AskResponse:
    # A plain `def` (not async): the RAG call blocks, so FastAPI runs it in a thread pool.
    if rag.client is None:
        prep = rag.prepare(body.question)  # no LLM configured: guardrails + retrieval only
        from rag import RagResult
        if isinstance(prep, RagResult):
            res = prep
        else:
            masked, sources, pii, ev = prep
            res = RagResult("LLM not configured: showing retrieved sources only.", "retrieval_only", sources, pii, ev)
    else:
        res = rag.answer(body.question)
    return AskResponse(
        status=res.status, answer=res.answer, pii_masked=res.pii_masked,
        sources=[Source(n=i, manual=c.source, page=c.page, section=c.section)
                 for i, c in enumerate(res.sources, start=1)],
    )
