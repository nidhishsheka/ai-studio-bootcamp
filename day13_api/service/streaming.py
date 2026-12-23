"""Day 20: streaming answers (Server-Sent Events) and answer feedback, for the chat UI.

POST /ask/stream  -> text/event-stream with these events, in order:
    meta     {answer_id, sources: [...], pii_masked: [...]}   sent first, so citation chips can render early
    token    {text}                                         repeated: answer pieces as the model writes them
    replace  {text}                                         only if the finished answer fails the citation check
    done     {status}
POST /feedback    {answer_id, rating: up|down, comment?} -> stored with the masked question and answer
"""

import json
import time
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from service.deps import get_rag, require_api_key
from service.schemas import AskRequest

router = APIRouter(dependencies=[Depends(require_api_key)])
FEEDBACK_FILE = Path(__file__).resolve().parents[1] / "data" / "feedback.jsonl"
_answers: OrderedDict[str, dict] = OrderedDict()  # recent answers, so feedback can be stored with its context
MAX_REMEMBERED = 500


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _remember(answer_id: str, record: dict) -> None:
    _answers[answer_id] = record
    while len(_answers) > MAX_REMEMBERED:
        _answers.popitem(last=False)


@router.post("/ask/stream")
def ask_stream(body: AskRequest, rag=Depends(get_rag)) -> StreamingResponse:
    from guardrails import REFUSAL, check_citations
    from rag import SYSTEM, RagResult, build_user_message

    def events():
        answer_id = uuid.uuid4().hex[:12]
        prep = rag.prepare(body.question)
        if isinstance(prep, RagResult):  # blocked or refused before the LLM: nothing to stream
            yield sse("meta", {"answer_id": answer_id, "sources": [], "pii_masked": prep.pii_masked})
            yield sse("token", {"text": prep.answer})
            _remember(answer_id, {"question": None, "answer": prep.answer, "status": prep.status})
            yield sse("done", {"status": prep.status})
            return
        masked, sources, pii, _ = prep
        yield sse("meta", {"answer_id": answer_id, "pii_masked": pii, "sources": [
            {"n": i, "manual": c.source, "page": c.page, "section": c.section} for i, c in enumerate(sources, 1)]})
        if rag.client is None:
            text = "LLM not configured on the server: here are the most relevant manual sections."
            yield sse("token", {"text": text})
            _remember(answer_id, {"question": masked, "answer": text, "status": "retrieval_only"})
            yield sse("done", {"status": "retrieval_only"})
            return
        text = ""
        try:
            with rag.client.messages.stream(model=rag.model, max_tokens=400, temperature=0, system=SYSTEM,
                                            messages=[{"role": "user", "content": build_user_message(masked, sources)}]) as s:
                for piece in s.text_stream:
                    text += piece
                    yield sse("token", {"text": piece})
        except Exception as e:  # the client shows an error state instead of hanging
            yield sse("done", {"status": "error", "detail": type(e).__name__})
            return
        ok, why = check_citations(text, len(sources))
        status = "refused_by_model" if why == "refusal" else ("answered" if ok else "failed_citation_check")
        if status == "failed_citation_check":
            # Streaming trade-off: the words were already shown, so the UI must swap them for the refusal.
            yield sse("replace", {"text": REFUSAL})
        _remember(answer_id, {"question": masked, "answer": text, "status": status})
        yield sse("done", {"status": status})

    # X-Accel-Buffering: tell proxies like nginx not to hold back the stream
    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class Feedback(BaseModel):
    answer_id: str = Field(min_length=6, max_length=40)
    rating: Literal["up", "down"]
    comment: str | None = Field(default=None, max_length=500)


@router.post("/feedback", status_code=201)
def feedback(fb: Feedback) -> dict:
    from guardrails import mask_pii
    ctx = _answers.get(fb.answer_id)
    if ctx is None:
        raise HTTPException(404, "unknown or expired answer_id")
    record = {"ts": time.time(), "answer_id": fb.answer_id, "rating": fb.rating,
              "comment": mask_pii(fb.comment)[0] if fb.comment else None, **ctx}
    FEEDBACK_FILE.parent.mkdir(exist_ok=True)
    with open(FEEDBACK_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"stored": True}
