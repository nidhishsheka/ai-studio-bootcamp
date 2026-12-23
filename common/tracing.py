"""Tracing for the RAG pipeline (Day 11).

Every question becomes one *trace* made of *spans* (one per pipeline step) with timings,
inputs/outputs and scores. Traces always go to a local JSONL file, and also to Langfuse
when LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are set in .env.

    tracer = Tracer("day11_evals/results/traces.jsonl")
    with tracer.trace("rag", input=question):
        with tracer.span("retrieve", as_type="retriever", input=question) as s:
            chunks = ...
            s.set(output=[c.section for c in chunks])
        tracer.score("faithfulness", 0.9)
"""

import json
import os
import time
import uuid
from contextlib import ExitStack, contextmanager
from pathlib import Path


def _langfuse():
    """Return a Langfuse client if the SDK is installed and keys are set, else None."""
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return None
    if os.getenv("LANGFUSE_PUBLIC_KEY", "").startswith("pk-lf-xxxx"):  # placeholder from .env.example
        return None
    try:
        from langfuse import get_client
        return get_client()
    except ImportError:
        return None


class Span:
    def __init__(self, record: dict, lf_obs=None):
        self.record, self.lf_obs = record, lf_obs

    def set(self, output=None, **metadata) -> None:
        if output is not None:
            self.record["output"] = output
        self.record.setdefault("metadata", {}).update(metadata)
        if self.lf_obs is not None:
            usage = {k: v for k in ("input_tokens", "output_tokens") if (v := metadata.get(k)) is not None}
            extra = {"usage_details": {"input": usage["input_tokens"], "output": usage["output_tokens"]}} \
                if len(usage) == 2 else {}
            self.lf_obs.update(output=output, metadata=metadata or None, **extra)


class NullTracer:
    """Does nothing. Used when no tracer is passed, so pipeline code never needs `if tracer:`."""

    @contextmanager
    def trace(self, name, input=None, **metadata):
        yield None

    @contextmanager
    def span(self, name, as_type="span", input=None, **kw):
        yield Span({})

    def score(self, name, value, comment=None):
        pass


class Tracer(NullTracer):
    def __init__(self, path: str | Path, use_langfuse: bool = True):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lf = _langfuse() if use_langfuse else None
        self._current: dict | None = None

    @property
    def langfuse_enabled(self) -> bool:
        return self.lf is not None

    @contextmanager
    def trace(self, name, input=None, **metadata):
        rec = {"trace_id": uuid.uuid4().hex, "name": name, "input": input, "metadata": metadata,
               "spans": [], "scores": {}, "start": time.time()}
        self._current = rec
        with ExitStack() as stack:
            if self.lf:
                obs = stack.enter_context(self.lf.start_as_current_observation(
                    name=name, as_type="chain", input=input, metadata=metadata))
                rec["langfuse_trace_id"] = self.lf.get_current_trace_id()
            try:
                yield rec
            finally:
                rec["duration_ms"] = round((time.time() - rec.pop("start")) * 1000, 1)
                if self.lf:
                    obs.update(output=rec.get("output"))
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, default=str, ensure_ascii=False) + "\n")
                self._current = None

    @contextmanager
    def span(self, name, as_type="span", input=None, **kw):
        rec = {"name": name, "type": as_type, "input": input}
        start = time.time()
        with ExitStack() as stack:
            lf_obs = None
            if self.lf:
                lf_obs = stack.enter_context(self.lf.start_as_current_observation(
                    name=name, as_type=as_type, input=input, **kw))
            try:
                yield Span(rec, lf_obs)
            finally:
                rec["duration_ms"] = round((time.time() - start) * 1000, 1)
                if self._current is not None:
                    self._current["spans"].append(rec)

    def score(self, name, value, comment=None):
        if self._current is None or value is None:
            return
        self._current["scores"][name] = value
        if self.lf:
            self.lf.score_current_trace(name=name, value=float(value), comment=comment)

    def flush(self):
        if self.lf:
            self.lf.flush()
